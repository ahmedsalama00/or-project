import uuid
from datetime import datetime

from sqlalchemy import String, Integer, Numeric, ForeignKey, DateTime, func
from app.db.types import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    template: Mapped[str] = mapped_column(String(50))
    model_version: Mapped[str] = mapped_column(String(20), default="0.1")
    status: Mapped[str] = mapped_column(String(20), default="RUNNING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OptimizationInput(Base):
    __tablename__ = "optimization_inputs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("optimization_runs.id"), unique=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    schema_version: Mapped[str] = mapped_column(String(20), default="1")


class OptimizationResult(Base):
    __tablename__ = "optimization_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("optimization_runs.id"), unique=True)
    solver_status: Mapped[str] = mapped_column(String(30))
    objective_value: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    result: Mapped[dict] = mapped_column(JSONB)
    solve_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)