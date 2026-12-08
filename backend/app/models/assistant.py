import uuid
from datetime import datetime

from sqlalchemy import Text, ForeignKey, DateTime, func
from app.db.types import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class AssistantSession(Base):
    __tablename__ = "assistant_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    message: Mapped[str] = mapped_column(Text)
    extracted: Mapped[dict] = mapped_column(JSONB)
    confirmed_params: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())