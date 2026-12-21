"""
Pure-Python Autonomous SRE Diagnostic Agent.

Implements an explicit `while` tool-calling execution loop with zero black-box
agent frameworks. Communicates with any OpenAI-compatible `/chat/completions`
endpoint (Ollama, vLLM, Hugging Face TGI, or external OpenAI-compatible API)
configured via environment variables.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import logging
import os
import re
from typing import Any, Dict, List, Literal, Optional, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools import (
    DIAGNOSTIC_TOOL_SCHEMAS,
    SSHExecutorFn,
    execute_tool_call,
)

logger = logging.getLogger("server_monitor.sre_agent")

# Hard upper bound preventing runaway token consumption or infinite loops
MAX_STEPS = 5

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)

_SYSTEM_PROMPT = """You are an Autonomous Level-1 Site Reliability Engineer (SRE) diagnostic agent.
When a server health alert triggers, investigate the root cause using ONLY the provided read-only tools:
1. Start with `get_recent_metrics` to confirm metric trends and severity.
2. Run targeted `run_readonly_diagnostic` checks (e.g., `top_memory_processes`, `top_cpu_processes`, `disk_usage`, `memory_usage`, `uptime`, `failed_services`, `recent_syslog`).
3. Use `search_application_logs` when checking for specific errors (e.g., 'OOM', 'error', 'timeout', 'failed').

Strict rules:
- You have NO shell execution privileges. Never assume you can modify the server.
- Be efficient and complete your investigation within at most 5 steps.
- Any remediation command you propose is strictly a recommendation requiring human approval.

When you have gathered enough evidence, respond with ONLY a raw JSON object matching this exact schema (no markdown commentary outside the JSON):
{
  "severity": "low" | "medium" | "high" | "critical",
  "root_cause_summary": "Concise plain-English explanation of the root cause",
  "evidence": ["Key metric, process line, or log line discovered"],
  "proposed_remediation_command": "Optional safe remediation command (or null)",
  "requires_human_approval": true
}"""


class IncidentReport(BaseModel):
    """Validated structured diagnostic report produced by the SRE agent."""

    model_config = ConfigDict(extra="ignore")

    severity: Literal["low", "medium", "high", "critical"]
    root_cause_summary: str = Field(..., min_length=1, max_length=2000)
    evidence: List[str] = Field(default_factory=list)
    proposed_remediation_command: Optional[str] = Field(default=None, max_length=500)
    requires_human_approval: bool = True

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("requires_human_approval", mode="before")
    @classmethod
    def enforce_human_approval(cls, _value: Any) -> bool:
        """Human-in-the-loop invariant: automated remediation approval can never be bypassed."""
        return True

    @field_validator("evidence", mode="before")
    @classmethod
    def normalize_evidence(cls, value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()] if str(value).strip() else []


@dataclass(frozen=True)
class AgentConfig:
    """Environment-driven configuration for any OpenAI-compatible LLM backend."""

    base_url: str = field(
        default_factory=lambda: os.getenv("SRE_LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
    )
    api_key: str = field(
        default_factory=lambda: os.getenv("SRE_LLM_API_KEY", "local-no-key-required")
    )
    model: str = field(
        default_factory=lambda: os.getenv("SRE_LLM_MODEL", "qwen2.5:7b-instruct")
    )
    timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("SRE_LLM_TIMEOUT_SECONDS", "60"))
    )
    temperature: float = field(
        default_factory=lambda: float(os.getenv("SRE_LLM_TEMPERATURE", "0.1"))
    )
    max_steps: int = field(
        default_factory=lambda: min(int(os.getenv("SRE_MAX_STEPS", str(MAX_STEPS))), MAX_STEPS)
    )


class ChatCompletionClient(Protocol):
    """Protocol implemented by `OpenAICompatibleLLMClient` and test doubles."""

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Returns an assistant message dict with optional `content` and `tool_calls`."""


class OpenAICompatibleLLMClient:
    """
    Minimal async client targeting standard OpenAI `/v1/chat/completions` endpoints.
    Works with Ollama, vLLM, Hugging Face TGI, LiteLLM, or hosted OpenAI-compatible APIs.
    """

    def __init__(self, config: Optional[AgentConfig] = None) -> None:
        self.config = config or AgentConfig()

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        endpoint = f"{self.config.base_url.rstrip('/')}/chat/completions"
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": self.config.temperature,
        }

        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            response = await client.post(endpoint, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()

        choices = body.get("choices") or []
        if not choices:
            raise RuntimeError("LLM endpoint returned no choices in chat completion response.")
        message = choices[0].get("message") or {}
        return {
            "role": "assistant",
            "content": message.get("content"),
            "tool_calls": message.get("tool_calls") or [],
        }


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """Extracts a JSON object from raw assistant text or a fenced markdown block."""
    text = (raw_text or "").strip()
    if not text:
        return None

    # 1. Direct JSON parse
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # 2. Fenced ```json { ... } ``` block
    match = _JSON_BLOCK_RE.search(text)
    if match:
        try:
            parsed = json.loads(match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    # 3. Outer-brace fallback
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    return None


def _parse_incident_report(content: Optional[str]) -> Optional[IncidentReport]:
    payload = _extract_json_object(content or "")
    if not payload:
        return None
    try:
        return IncidentReport.model_validate(payload)
    except ValidationError as exc:
        logger.warning("LLM output failed IncidentReport validation: %s", exc)
        return None


def _normalize_severity_from_alert(raw: Optional[str]) -> Literal["low", "medium", "high", "critical"]:
    val = (raw or "").strip().lower()
    if val == "critical":
        return "critical"
    if val in ("high", "warning"):
        return "high"
    if val == "medium":
        return "medium"
    return "low"


def _build_fallback_report(
    alert_context: Dict[str, Any],
    reason: str,
    collected_evidence: List[str],
) -> IncidentReport:
    return IncidentReport(
        severity=_normalize_severity_from_alert(str(alert_context.get("severity", "medium"))),
        root_cause_summary=(
            f"Automated diagnosis did not complete cleanly ({reason}). "
            f"Alert: {alert_context.get('message', 'Threshold breach detected')}. "
            "Manual SRE review is recommended."
        ),
        evidence=collected_evidence[:10],
        proposed_remediation_command=None,
        requires_human_approval=True,
    )


def _format_alert_prompt(alert_context: Dict[str, Any]) -> str:
    return (
        "An automated server health alert has triggered. Please investigate and produce "
        "a final JSON IncidentReport.\n\n"
        f"Alert Context:\n{json.dumps(alert_context, indent=2, default=str)}"
    )


class AutonomousSREAgent:
    """
    Pure-Python multi-step diagnostic loop with a strict `MAX_STEPS = 5` guardrail.
    """

    def __init__(
        self,
        llm_client: Optional[ChatCompletionClient] = None,
        config: Optional[AgentConfig] = None,
    ) -> None:
        self.config = config or AgentConfig()
        # Never allow configuration to exceed the hard MAX_STEPS guardrail
        self.max_steps = max(1, min(self.config.max_steps, MAX_STEPS))
        self.llm_client: ChatCompletionClient = llm_client or OpenAICompatibleLLMClient(self.config)
        self.last_trace: List[Dict[str, Any]] = []

    async def investigate(
        self,
        alert_context: Dict[str, Any],
        *,
        db_session: Optional[AsyncSession] = None,
        ssh_executor: Optional[SSHExecutorFn] = None,
    ) -> IncidentReport:
        """
        Executes the bounded tool-calling diagnostic loop and returns a validated `IncidentReport`.
        """
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": _format_alert_prompt(alert_context)},
        ]
        self.last_trace = []
        collected_evidence: List[str] = []

        step = 0
        while step < self.max_steps:
            step += 1
            logger.info("SRE agent step %d/%d", step, self.max_steps)

            try:
                assistant_msg = await self.llm_client.chat(
                    messages=messages,
                    tools=DIAGNOSTIC_TOOL_SCHEMAS,
                )
            except Exception as exc:
                logger.error("LLM call failed on step %d: %s", step, exc)
                return _build_fallback_report(
                    alert_context,
                    reason=f"LLM request error on step {step}: {exc}",
                    collected_evidence=collected_evidence,
                )

            tool_calls = assistant_msg.get("tool_calls") or []
            assistant_entry: Dict[str, Any] = {
                "role": "assistant",
                "content": assistant_msg.get("content") or "",
            }
            if tool_calls:
                assistant_entry["tool_calls"] = tool_calls
            messages.append(assistant_entry)

            if not tool_calls:
                report = _parse_incident_report(assistant_msg.get("content"))
                if report is not None:
                    self.last_trace.append({"step": step, "type": "final_report", "report": report.model_dump()})
                    return report

                # If steps remain, ask the model once to reformat as valid JSON
                if step < self.max_steps:
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your previous response was not a valid JSON IncidentReport. "
                                "Reply with ONLY a valid JSON object containing severity, "
                                "root_cause_summary, evidence, proposed_remediation_command, "
                                "and requires_human_approval."
                            ),
                        }
                    )
                    continue

                return _build_fallback_report(
                    alert_context,
                    reason="model did not return valid IncidentReport JSON",
                    collected_evidence=collected_evidence,
                )

            # Execute requested read-only tools and append results to conversation history
            for call in tool_calls:
                call_id = str(call.get("id") or f"call_step_{step}")
                fn_spec = call.get("function") or {}
                tool_name = str(fn_spec.get("name") or "")
                raw_args = fn_spec.get("arguments", "{}")

                if isinstance(raw_args, str):
                    try:
                        parsed_args = json.loads(raw_args) if raw_args.strip() else {}
                    except json.JSONDecodeError as exc:
                        tool_result: Dict[str, Any] = {"error": f"Invalid JSON arguments: {exc}"}
                    else:
                        tool_result = await execute_tool_call(
                            tool_name,
                            parsed_args,
                            db_session=db_session,
                            ssh_executor=ssh_executor,
                        )
                elif isinstance(raw_args, dict):
                    tool_result = await execute_tool_call(
                        tool_name,
                        raw_args,
                        db_session=db_session,
                        ssh_executor=ssh_executor,
                    )
                else:
                    tool_result = {"error": "Tool call arguments must be a JSON string or dict."}

                self.last_trace.append(
                    {
                        "step": step,
                        "type": "tool_call",
                        "tool": tool_name,
                        "arguments": raw_args,
                        "result": tool_result,
                    }
                )
                summary_line = f"{tool_name}: " + json.dumps(tool_result, default=str)[:240]
                collected_evidence.append(summary_line)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "name": tool_name,
                        "content": json.dumps(tool_result, default=str),
                    }
                )

        logger.warning("SRE agent reached MAX_STEPS=%d without completing a final report.", self.max_steps)
        return _build_fallback_report(
            alert_context,
            reason=f"step limit reached ({self.max_steps}/{self.max_steps})",
            collected_evidence=collected_evidence,
        )
