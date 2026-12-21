"""
Safe read-only diagnostic tools, strict command allowlist enforcement, and
OpenAI-compatible JSON tool schemas for the Autonomous SRE Diagnostic Agent.

Security guarantees:
- Fail-closed exact-match allowlist for remote shell commands.
- Zero unrestricted bash/shell access and zero `shell=True` subprocess calls.
- Shell chaining/injection characters (`;`, `&&`, `||`, `|`, `>`, `<`, backticks,
  `$()`, newlines, null bytes) are rejected unless the entire command exactly
  matches a pre-approved static pipeline in `APPROVED_DIAGNOSTIC_COMMANDS`.
- `search_application_logs` fetches logs using only static allowlisted `tail`
  commands and filters by `keyword` in Python — no LLM/user text is ever
  interpolated into a remote shell command.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import enum
import logging
import re
import shlex
import subprocess
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.session import AsyncSessionLocal
from app.models.metric import ServerMetric
from app.models.server import AuthType, Server
from app.monitoring.ssh_client import SecureSSHClient
from app.services.server_service import ServerService

logger = logging.getLogger("server_monitor.sre_agent.tools")

MAX_OUTPUT_CHARS = 4000
MAX_LOG_LINES = 200
MAX_METRIC_SAMPLES = 100
MAX_LOOKBACK_MINUTES = 1440


class CommandSecurityError(ValueError):
    """Raised when a command, check name, or log search input violates security policy."""


class DiagnosticCheckName(str, enum.Enum):
    """Strict enum of permitted read-only diagnostic checks."""

    TOP_MEMORY_PROCESSES = "top_memory_processes"
    TOP_CPU_PROCESSES = "top_cpu_processes"
    DISK_USAGE = "disk_usage"
    MEMORY_USAGE = "memory_usage"
    UPTIME = "uptime"
    FAILED_SERVICES = "failed_services"
    RECENT_SYSLOG = "recent_syslog"


# Exact pre-approved static read-only commands (includes static safe pipelines)
APPROVED_DIAGNOSTIC_COMMANDS: Dict[DiagnosticCheckName, str] = {
    DiagnosticCheckName.TOP_MEMORY_PROCESSES: "ps aux --sort=-%mem | head -n 10",
    DiagnosticCheckName.TOP_CPU_PROCESSES: "ps aux --sort=-%cpu | head -n 10",
    DiagnosticCheckName.DISK_USAGE: "df -h",
    DiagnosticCheckName.MEMORY_USAGE: "free -m",
    DiagnosticCheckName.UPTIME: "uptime",
    DiagnosticCheckName.FAILED_SERVICES: "systemctl --failed",
    DiagnosticCheckName.RECENT_SYSLOG: "tail -n 50 /var/log/syslog",
}

# Additional static read-only log fetch variants (never dynamically constructed)
_APPROVED_LOG_FETCH_COMMANDS: Dict[int, str] = {
    50: "tail -n 50 /var/log/syslog",
    100: "tail -n 100 /var/log/syslog",
    200: "tail -n 200 /var/log/syslog",
}

# Complete fail-closed allowlist of exact strings permitted for execution
APPROVED_STATIC_COMMANDS: frozenset[str] = frozenset(
    list(APPROVED_DIAGNOSTIC_COMMANDS.values()) + list(_APPROVED_LOG_FETCH_COMMANDS.values())
)

# Forbidden shell metacharacters / injection sequences for any non-allowlisted command
_FORBIDDEN_SHELL_TOKENS: Tuple[str, ...] = (
    ";",
    "&&",
    "||",
    "|",
    ">",
    "<",
    "`",
    "$(",
    "${",
    "\n",
    "\r",
    "\x00",
)

# Safe keyword pattern for Python-side log filtering (rejects shell/control chars)
_SAFE_KEYWORD_PATTERN = re.compile(r"^[A-Za-z0-9_.:/\- ]{1,64}$")

SSHExecutorFn = Callable[[Server, str], Tuple[str, str, int]]


def validate_readonly_command(command: str) -> str:
    """
    Validates that `command` is safe and strictly read-only.

    Only exact matches against `APPROVED_STATIC_COMMANDS` are allowed.
    Any command containing shell chaining/injection characters or not present
    in the pre-approved allowlist raises `CommandSecurityError`.
    """
    if not isinstance(command, str) or not command.strip():
        raise CommandSecurityError("Diagnostic command must be a non-empty string.")

    # Reject control characters immediately even if stripped would match
    if "\x00" in command or "\n" in command or "\r" in command:
        raise CommandSecurityError("Command contains forbidden control or newline characters.")

    # Exact fail-closed check BEFORE token check so pre-approved static pipelines pass
    if command in APPROVED_STATIC_COMMANDS:
        return command

    # Provide explicit rejection reason for shell chaining / injection attempts
    for token in _FORBIDDEN_SHELL_TOKENS:
        if token in command:
            raise CommandSecurityError(
                f"Command rejected: contains forbidden shell metacharacter '{token}'."
            )

    raise CommandSecurityError(
        "Command rejected: command is not in the approved read-only diagnostic allowlist."
    )


def validate_check_name(check_name: str) -> DiagnosticCheckName:
    """Resolves a string `check_name` strictly against `DiagnosticCheckName`."""
    if not isinstance(check_name, str) or not check_name.strip():
        raise CommandSecurityError("check_name must be a non-empty string.")
    normalized = check_name.strip()
    try:
        return DiagnosticCheckName(normalized)
    except ValueError as exc:
        allowed = ", ".join(c.value for c in DiagnosticCheckName)
        raise CommandSecurityError(
            f"Unsupported diagnostic check '{normalized}'. Allowed checks: {allowed}."
        ) from exc


def validate_log_keyword(keyword: str) -> str:
    """Validates a log search keyword and rejects injection/control characters."""
    if not isinstance(keyword, str):
        raise CommandSecurityError("Log search keyword must be a string.")
    cleaned = keyword.strip()
    if not cleaned:
        raise CommandSecurityError("Log search keyword must not be empty.")
    for token in _FORBIDDEN_SHELL_TOKENS:
        if token in cleaned:
            raise CommandSecurityError(
                f"Log search keyword rejected: contains forbidden character '{token}'."
            )
    if not _SAFE_KEYWORD_PATTERN.fullmatch(cleaned):
        raise CommandSecurityError(
            "Log search keyword rejected: only alphanumeric characters and _ . : / - space (max 64 chars) are allowed."
        )
    return cleaned


def _truncate_output(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n... [truncated {len(text) - limit} chars]"


def _parse_server_id(server_id: str | int) -> Tuple[Optional[int], bool]:
    """Returns `(numeric_id, is_local)` or raises `ValueError` for invalid IDs."""
    if isinstance(server_id, int):
        if server_id <= 0:
            raise ValueError(f"Invalid server_id: {server_id}")
        return server_id, False
    raw = str(server_id).strip()
    if raw.lower() == "local":
        return None, True
    if not raw.isdigit() or int(raw) <= 0:
        raise ValueError(f"Invalid server_id '{server_id}'. Expected a positive integer ID or 'local'.")
    return int(raw), False


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _run_local_allowlisted_command(command: str, timeout: int = 15) -> Tuple[str, str, int]:
    """
    Executes an already-validated static command locally without `shell=True`.
    Static single-pipe commands are wired directly via `subprocess.Popen`.
    """
    safe_cmd = validate_readonly_command(command)
    stages = [shlex.split(part.strip()) for part in safe_cmd.split("|")]
    if len(stages) == 1:
        proc = subprocess.run(
            stages[0],
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.stdout.strip(), proc.stderr.strip(), proc.returncode

    if len(stages) == 2:
        p1 = subprocess.Popen(
            stages[0],
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert p1.stdout is not None
        p2 = subprocess.Popen(
            stages[1],
            shell=False,
            stdin=p1.stdout,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        p1.stdout.close()
        out, err2 = p2.communicate(timeout=timeout)
        _, err1 = p1.communicate(timeout=timeout)
        combined_err = "\n".join(e.strip() for e in (err1, err2) if e and e.strip())
        return out.strip(), combined_err, p2.returncode

    raise CommandSecurityError("Unexpected pipeline depth in allowlisted command.")


def _sync_execute_ssh_command(server: Server, command: str) -> Tuple[str, str, int]:
    """Executes an already-validated static command on a remote host via `SecureSSHClient`."""
    safe_cmd = validate_readonly_command(command)
    credential, passphrase = ServerService.decrypt_server_credentials(server)
    if not credential:
        raise RuntimeError(f"No {server.auth_type.value} credentials configured for server '{server.name}'.")

    client = SecureSSHClient(
        hostname=server.hostname,
        port=server.ssh_port,
        username=server.ssh_username,
        timeout=settings.SSH_CONNECTION_TIMEOUT_SECONDS,
        strict_host_key=settings.SSH_STRICT_HOST_KEY_CHECKING,
    )
    with client:
        if server.auth_type == AuthType.SSH_KEY:
            client.connect(private_key_str=credential, passphrase=passphrase)
        else:
            client.connect(password=credential)
        # `require_whitelisted=False` is safe ONLY because `validate_readonly_command`
        # already enforced exact membership in `APPROVED_STATIC_COMMANDS` above.
        return client.execute_command(
            safe_cmd,
            timeout=settings.SSH_COMMAND_TIMEOUT_SECONDS,
            require_whitelisted=False,
        )


def _select_static_log_command(lines: int) -> str:
    """Maps requested line count to a static allowlisted `tail` command."""
    if lines <= 50:
        return _APPROVED_LOG_FETCH_COMMANDS[50]
    if lines <= 100:
        return _APPROVED_LOG_FETCH_COMMANDS[100]
    return _APPROVED_LOG_FETCH_COMMANDS[200]


async def _load_server(server_id: int, db_session: Optional[AsyncSession]) -> Optional[Server]:
    if db_session is not None:
        return await db_session.get(Server, server_id)
    async with AsyncSessionLocal() as session:
        return await session.get(Server, server_id)


async def get_recent_metrics(
    server_id: str,
    minutes: int = 15,
    *,
    db_session: Optional[AsyncSession] = None,
) -> Dict[str, Any]:
    """
    Fetches recent CPU, RAM, disk, and network telemetry history from the database.
    """
    numeric_id, is_local = _parse_server_id(server_id)
    if is_local or numeric_id is None:
        return {
            "server_id": str(server_id),
            "error": "Database metrics require a registered numeric server_id.",
            "samples": [],
        }

    lookback = max(1, min(int(minutes), MAX_LOOKBACK_MINUTES))
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=lookback)

    async def _query(session: AsyncSession) -> Dict[str, Any]:
        server = await session.get(Server, numeric_id)
        if not server:
            return {
                "server_id": str(numeric_id),
                "error": f"Server #{numeric_id} not found.",
                "samples": [],
            }

        stmt = (
            select(ServerMetric)
            .where(ServerMetric.server_id == numeric_id, ServerMetric.created_at >= cutoff)
            .order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc())
            .limit(MAX_METRIC_SAMPLES)
        )
        rows = list((await session.execute(stmt)).scalars().all())
        rows.reverse()

        if not rows:
            return {
                "server_id": str(numeric_id),
                "server_name": server.name,
                "hostname": server.hostname,
                "status": server.status.value,
                "minutes": lookback,
                "sample_count": 0,
                "summary": None,
                "samples": [],
            }

        count = len(rows)
        latest = rows[-1]
        summary = {
            "avg_cpu_percent": round(sum(r.cpu_usage_percent for r in rows) / count, 2),
            "max_cpu_percent": round(max(r.cpu_usage_percent for r in rows), 2),
            "avg_memory_percent": round(sum(r.memory_usage_percent for r in rows) / count, 2),
            "max_memory_percent": round(max(r.memory_usage_percent for r in rows), 2),
            "avg_disk_percent": round(sum(r.disk_usage_percent for r in rows) / count, 2),
            "max_disk_percent": round(max(r.disk_usage_percent for r in rows), 2),
            "latest_load_avg_1m": latest.load_avg_1m,
            "latest_uptime_seconds": latest.uptime_seconds,
            "latest_running_processes": latest.running_processes_count,
            "latest_top_processes": _truncate_output(latest.top_processes_snapshot or "", 1000) or None,
        }
        samples = [
            {
                "timestamp": _ensure_utc(r.created_at).isoformat(),
                "cpu_usage_percent": r.cpu_usage_percent,
                "memory_usage_percent": r.memory_usage_percent,
                "memory_used_mb": r.memory_used_mb,
                "memory_total_mb": r.memory_total_mb,
                "disk_usage_percent": r.disk_usage_percent,
                "disk_used_gb": r.disk_used_gb,
                "disk_total_gb": r.disk_total_gb,
                "network_rx_bytes": r.network_rx_bytes or 0.0,
                "network_tx_bytes": r.network_tx_bytes or 0.0,
                "load_avg_1m": r.load_avg_1m,
                "uptime_seconds": r.uptime_seconds,
            }
            for r in rows[-20:]
        ]
        return {
            "server_id": str(numeric_id),
            "server_name": server.name,
            "hostname": server.hostname,
            "status": server.status.value,
            "minutes": lookback,
            "sample_count": count,
            "summary": summary,
            "samples": samples,
        }

    if db_session is not None:
        return await _query(db_session)
    async with AsyncSessionLocal() as session:
        return await _query(session)


async def run_readonly_diagnostic(
    server_id: str,
    check_name: str,
    *,
    db_session: Optional[AsyncSession] = None,
    ssh_executor: Optional[SSHExecutorFn] = None,
) -> Dict[str, Any]:
    """
    Maps a safe `DiagnosticCheckName` enum value to its exact pre-approved static
    command and executes it via `SecureSSHClient` (or local `shell=False` subprocess
    when `server_id == "local"`).
    """
    check_enum = validate_check_name(check_name)
    command = validate_readonly_command(APPROVED_DIAGNOSTIC_COMMANDS[check_enum])
    numeric_id, is_local = _parse_server_id(server_id)

    if is_local:
        try:
            stdout, stderr, exit_code = await asyncio.to_thread(
                _run_local_allowlisted_command,
                command,
                settings.SSH_COMMAND_TIMEOUT_SECONDS,
            )
            return {
                "server_id": "local",
                "check_name": check_enum.value,
                "command": command,
                "exit_code": exit_code,
                "output": _truncate_output(stdout),
                "error": _truncate_output(stderr, 1000) if stderr else None,
            }
        except Exception as exc:
            return {
                "server_id": "local",
                "check_name": check_enum.value,
                "command": command,
                "exit_code": -1,
                "output": "",
                "error": str(exc),
            }

    assert numeric_id is not None
    server = await _load_server(numeric_id, db_session)
    if not server:
        return {
            "server_id": str(numeric_id),
            "check_name": check_enum.value,
            "command": command,
            "exit_code": -1,
            "output": "",
            "error": f"Server #{numeric_id} not found.",
        }

    executor = ssh_executor or _sync_execute_ssh_command
    try:
        stdout, stderr, exit_code = await asyncio.to_thread(executor, server, command)
        return {
            "server_id": str(numeric_id),
            "server_name": server.name,
            "check_name": check_enum.value,
            "command": command,
            "exit_code": exit_code,
            "output": _truncate_output(stdout),
            "error": _truncate_output(stderr, 1000) if stderr else None,
        }
    except Exception as exc:
        logger.warning("Diagnostic '%s' failed on server #%d: %s", check_enum.value, numeric_id, exc)
        return {
            "server_id": str(numeric_id),
            "server_name": server.name,
            "check_name": check_enum.value,
            "command": command,
            "exit_code": -1,
            "output": "",
            "error": str(exc),
        }


async def search_application_logs(
    server_id: str,
    keyword: str,
    lines: int = 50,
    *,
    db_session: Optional[AsyncSession] = None,
    ssh_executor: Optional[SSHExecutorFn] = None,
) -> Dict[str, Any]:
    """
    Safely searches recent syslog entries for `keyword`.

    The remote command is always a static allowlisted `tail` command; `keyword`
    and line slicing are strictly validated and applied in Python so no untrusted
    input can ever reach a shell interpreter.
    """
    safe_keyword = validate_log_keyword(keyword)
    clamped_lines = max(1, min(int(lines), MAX_LOG_LINES))
    command = validate_readonly_command(_select_static_log_command(clamped_lines))
    numeric_id, is_local = _parse_server_id(server_id)

    try:
        if is_local:
            stdout, stderr, exit_code = await asyncio.to_thread(
                _run_local_allowlisted_command,
                command,
                settings.SSH_COMMAND_TIMEOUT_SECONDS,
            )
            server_name = "local"
        else:
            assert numeric_id is not None
            server = await _load_server(numeric_id, db_session)
            if not server:
                return {
                    "server_id": str(numeric_id),
                    "keyword": safe_keyword,
                    "lines_scanned": 0,
                    "matches": [],
                    "error": f"Server #{numeric_id} not found.",
                }
            executor = ssh_executor or _sync_execute_ssh_command
            stdout, stderr, exit_code = await asyncio.to_thread(executor, server, command)
            server_name = server.name
    except Exception as exc:
        return {
            "server_id": str(server_id),
            "keyword": safe_keyword,
            "lines_scanned": 0,
            "matches": [],
            "error": str(exc),
        }

    recent_lines = stdout.splitlines()[-clamped_lines:] if stdout else []
    needle = safe_keyword.lower()
    matches = [line for line in recent_lines if needle in line.lower()]
    joined_matches = _truncate_output("\n".join(matches))

    return {
        "server_id": str(server_id),
        "server_name": server_name,
        "keyword": safe_keyword,
        "command": command,
        "exit_code": exit_code,
        "lines_scanned": len(recent_lines),
        "match_count": len(matches),
        "matches": joined_matches.splitlines() if joined_matches else [],
        "error": _truncate_output(stderr, 1000) if stderr else None,
    }


# Standard OpenAI-compatible function/tool-calling JSON schemas
DIAGNOSTIC_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_recent_metrics",
            "description": (
                "Fetch recent CPU, RAM, disk, load average, and network telemetry history "
                "for a monitored server from the monitoring database."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "server_id": {
                        "type": "string",
                        "description": "Numeric ID of the monitored server as a string (e.g. '1').",
                    },
                    "minutes": {
                        "type": "integer",
                        "description": "Lookback window in minutes (1 to 1440, default 15).",
                        "default": 15,
                        "minimum": 1,
                        "maximum": 1440,
                    },
                },
                "required": ["server_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_readonly_diagnostic",
            "description": (
                "Execute a single pre-approved read-only diagnostic check on a monitored server. "
                "Arbitrary shell commands are strictly forbidden; only enum check_name values are allowed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "server_id": {
                        "type": "string",
                        "description": "Numeric server ID (e.g. '1') or 'local'.",
                    },
                    "check_name": {
                        "type": "string",
                        "enum": [check.value for check in DiagnosticCheckName],
                        "description": "Pre-approved read-only diagnostic check identifier.",
                    },
                },
                "required": ["server_id", "check_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_application_logs",
            "description": (
                "Safely search recent /var/log/syslog entries on a server for a specific keyword "
                "or error pattern (case-insensitive, filtered safely without shell interpolation)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "server_id": {
                        "type": "string",
                        "description": "Numeric server ID (e.g. '1') or 'local'.",
                    },
                    "keyword": {
                        "type": "string",
                        "description": "Plain keyword to search for (e.g. 'OOM', 'error', 'nginx').",
                    },
                    "lines": {
                        "type": "integer",
                        "description": "Number of recent log lines to scan (1 to 200, default 50).",
                        "default": 50,
                        "minimum": 1,
                        "maximum": 200,
                    },
                },
                "required": ["server_id", "keyword"],
                "additionalProperties": False,
            },
        },
    },
]


async def execute_tool_call(
    tool_name: str,
    arguments: Dict[str, Any],
    *,
    db_session: Optional[AsyncSession] = None,
    ssh_executor: Optional[SSHExecutorFn] = None,
) -> Dict[str, Any]:
    """
    Dispatches an LLM-requested tool call safely with full validation and
    structured error handling so bad tool arguments never crash the agent loop.
    """
    if not isinstance(arguments, dict):
        return {"error": f"Tool arguments for '{tool_name}' must be a JSON object."}

    try:
        if tool_name == "get_recent_metrics":
            allowed_keys = {"server_id", "minutes"}
            unexpected = set(arguments.keys()) - allowed_keys
            if unexpected:
                return {"error": f"Unexpected arguments for get_recent_metrics: {sorted(unexpected)}"}
            if "server_id" not in arguments:
                return {"error": "Missing required argument 'server_id'."}
            return await get_recent_metrics(
                server_id=str(arguments["server_id"]),
                minutes=int(arguments.get("minutes", 15)),
                db_session=db_session,
            )

        if tool_name == "run_readonly_diagnostic":
            allowed_keys = {"server_id", "check_name"}
            unexpected = set(arguments.keys()) - allowed_keys
            if unexpected:
                return {"error": f"Unexpected arguments for run_readonly_diagnostic: {sorted(unexpected)}"}
            if "server_id" not in arguments or "check_name" not in arguments:
                return {"error": "Arguments 'server_id' and 'check_name' are required."}
            return await run_readonly_diagnostic(
                server_id=str(arguments["server_id"]),
                check_name=str(arguments["check_name"]),
                db_session=db_session,
                ssh_executor=ssh_executor,
            )

        if tool_name == "search_application_logs":
            allowed_keys = {"server_id", "keyword", "lines"}
            unexpected = set(arguments.keys()) - allowed_keys
            if unexpected:
                return {"error": f"Unexpected arguments for search_application_logs: {sorted(unexpected)}"}
            if "server_id" not in arguments or "keyword" not in arguments:
                return {"error": "Arguments 'server_id' and 'keyword' are required."}
            return await search_application_logs(
                server_id=str(arguments["server_id"]),
                keyword=str(arguments["keyword"]),
                lines=int(arguments.get("lines", 50)),
                db_session=db_session,
                ssh_executor=ssh_executor,
            )

        return {"error": f"Unknown or disallowed tool '{tool_name}'."}
    except (CommandSecurityError, ValueError, TypeError) as exc:
        logger.warning("Blocked invalid tool call '%s': %s", tool_name, exc)
        return {"error": str(exc), "blocked": True}
    except Exception as exc:
        logger.exception("Unexpected error executing tool '%s'", tool_name)
        return {"error": f"Tool execution failed: {exc}"}
