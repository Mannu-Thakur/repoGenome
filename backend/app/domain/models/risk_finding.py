import uuid
from sqlalchemy import String, Float, ForeignKey, Enum as SQLEnum, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import FindingType, RiskLevel

class RiskFinding(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'risk_findings'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    finding_type: Mapped[FindingType] = mapped_column(SQLEnum(FindingType, name='finding_type_enum'), nullable=False)
    severity: Mapped[RiskLevel] = mapped_column(SQLEnum(RiskLevel, name='risk_level_enum'), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    target_name: Mapped[str] = mapped_column(String(1024), nullable=False)
    description: Mapped[str] = mapped_column(String(2048), nullable=False)
    explanation: Mapped[str] = mapped_column(String, nullable=False)
    evidence: Mapped[dict[str, object] | None] = mapped_column(JSON)
    recommendations: Mapped[dict[str, object] | None] = mapped_column(JSON)
    graph_node_id: Mapped[str | None] = mapped_column(String(255))
    auto_detected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

