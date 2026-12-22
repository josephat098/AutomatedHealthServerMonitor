from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from agent.chat_agent import (
    ChatAgentConfig,
    SCOPE_DESCRIPTION,
    SystemChatAgent,
    build_capabilities_for_user,
    build_suggested_questions,
    is_llm_configured,
)
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantStatusResponse,
)
from app.services.audit_service import AuditService

router = APIRouter()


@router.get(
    "/status",
    response_model=AssistantStatusResponse,
    summary="Get AI Assistant status, capabilities, and suggested system questions",
)
async def get_assistant_status(
    current_user: User = Depends(get_current_user),
):
    cfg = ChatAgentConfig()
    llm_ready = is_llm_configured(cfg)
    role_name = current_user.role_name
    return AssistantStatusResponse(
        available=True,
        mode="llm" if llm_ready else "builtin",
        llm_configured=llm_ready,
        model=cfg.model if llm_ready else None,
        scope_description=SCOPE_DESCRIPTION,
        capabilities=build_capabilities_for_user(role_name),
        suggested_questions=build_suggested_questions(role_name),
    )


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Chat with the system-scoped AI Assistant",
)
async def chat_with_assistant(
    request: Request,
    payload: AssistantChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    agent = SystemChatAgent()
    messages = [{"role": m.role, "content": m.content} for m in payload.messages]
    latest_query = messages[-1]["content"]

    result = await agent.reply(
        messages,
        user=current_user,
        db_session=db,
        focused_server_id=payload.server_id,
    )

    tools_label = ",".join(t["tool"] for t in result.get("tools_used", [])) or "none"
    await AuditService.log_event(
        db,
        action="AI_ASSISTANT_QUERY",
        resource_type="assistant",
        resource_id=str(payload.server_id) if payload.server_id is not None else "system",
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=(
            f"mode={result['mode']} | in_scope={result['in_scope']} | "
            f"tools={tools_label} | query={latest_query[:120]}"
        ),
    )
    await db.commit()

    return AssistantChatResponse.model_validate(result)
