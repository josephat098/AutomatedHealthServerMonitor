"""
Autonomous SRE Diagnostic Agent package.

Provides a framework-free, read-only, tool-calling diagnostic loop that
integrates with the Automated Remote Server Health Monitor backend.
"""
from agent.sre_agent import (
    MAX_STEPS,
    AgentConfig,
    AutonomousSREAgent,
    IncidentReport,
    OpenAICompatibleLLMClient,
)
from agent.tools import (
    APPROVED_DIAGNOSTIC_COMMANDS,
    DIAGNOSTIC_TOOL_SCHEMAS,
    CommandSecurityError,
    DiagnosticCheckName,
    get_recent_metrics,
    run_readonly_diagnostic,
    search_application_logs,
    validate_readonly_command,
)
from agent.integration_hook import (
    AlertPayload,
    on_health_alert_triggered,
    schedule_sre_investigation,
)
from agent.chat_agent import (
    CHAT_TOOL_SCHEMAS,
    ChatAgentConfig,
    SystemChatAgent,
    check_system_scope,
    execute_chat_tool_call,
    is_llm_configured,
)

__all__ = [
    "APPROVED_DIAGNOSTIC_COMMANDS",
    "AgentConfig",
    "AlertPayload",
    "AutonomousSREAgent",
    "CHAT_TOOL_SCHEMAS",
    "ChatAgentConfig",
    "CommandSecurityError",
    "DIAGNOSTIC_TOOL_SCHEMAS",
    "DiagnosticCheckName",
    "IncidentReport",
    "MAX_STEPS",
    "OpenAICompatibleLLMClient",
    "SystemChatAgent",
    "check_system_scope",
    "execute_chat_tool_call",
    "get_recent_metrics",
    "is_llm_configured",
    "on_health_alert_triggered",
    "run_readonly_diagnostic",
    "schedule_sre_investigation",
    "search_application_logs",
    "validate_readonly_command",
]
