from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class AssistantMessageInput(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message content must not be empty.")
        return cleaned


class AssistantChatRequest(BaseModel):
    messages: List[AssistantMessageInput] = Field(..., min_length=1, max_length=20)
    server_id: Optional[int] = Field(default=None, ge=1)

    @field_validator("messages")
    @classmethod
    def last_message_must_be_user(cls, value: List[AssistantMessageInput]) -> List[AssistantMessageInput]:
        if value[-1].role != "user":
            raise ValueError("The last message in the conversation must have role 'user'.")
        return value


class AssistantToolTrace(BaseModel):
    tool: str
    status: Literal["ok", "blocked", "error"]
    summary: str


class AssistantChatResponse(BaseModel):
    reply: str
    in_scope: bool
    mode: Literal["llm", "builtin"]
    model: Optional[str] = None
    tools_used: List[AssistantToolTrace] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    fallback_used: bool = False
    note: Optional[str] = None
    created_at: datetime


class AssistantStatusResponse(BaseModel):
    available: bool = True
    mode: Literal["llm", "builtin"]
    llm_configured: bool
    model: Optional[str] = None
    scope_description: str
    capabilities: List[str] = Field(default_factory=list)
    suggested_questions: List[str] = Field(default_factory=list)
