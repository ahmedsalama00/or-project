import uuid
from typing import Any, Optional
from pydantic import BaseModel, Field


class ExtractRequest(BaseModel):
    factory_id: uuid.UUID
    message: str = Field(min_length=1)
    session_id: Optional[uuid.UUID] = None       # continue an existing conversation
    context: dict[str, Any] = {}


class AnswerRequest(BaseModel):
    session_id: uuid.UUID
    answers: dict[str, Any] = {}                 # {"budget": {"value": 300000, "unit": "EGP"}, "demand_policy": "shortage_allowed"}


class ConfirmRequest(BaseModel):
    session_id: uuid.UUID
    edited_parameters: dict[str, Any] = {}
    budget: Optional[float] = None
    demand_policy: Optional[str] = None
