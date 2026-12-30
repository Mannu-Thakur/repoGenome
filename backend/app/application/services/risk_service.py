import uuid
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.infrastructure.postgres.repositories.risk_repository import RiskRepository
from app.domain.enums import RiskLevel, FindingType
from app.domain.models import Repository, RepositoryVersion

logger = structlog.get_logger(__name__)

_SEVERITY_WEIGHTS = {
    "critical": 25,
    "high": 15,
    "medium": 7,
    "low": 2,
}


class RiskService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def get_risks(
        self,
        repository_id: uuid.UUID,
        severity: Optional[str] = None,
        finding_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        logger.info(
            "Getting risks",
            repository_id=str(repository_id),
            severity=severity,
            finding_type=finding_type,
        )
        if not self.session:
            return []

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        v_result = await self.session.execute(version_stmt)
        version_id = v_result.scalars().first()
        if not version_id:
            return []

        sev_enum: Optional[RiskLevel] = None
        if severity and severity.upper() != "ALL":
            try:
                sev_enum = RiskLevel(severity.strip().lower())
            except ValueError:
                return []

        type_enum: Optional[FindingType] = None
        if finding_type and finding_type.upper() != "ALL":
            normalized_type = finding_type.strip().lower().replace(" ", "_")
            try:
                type_enum = FindingType(normalized_type)
            except ValueError:
                return []

        repo = RiskRepository(self.session)
        findings = await repo.list_by_repository(
            version_id,
            severity=sev_enum,
            finding_type=type_enum,
            limit=max(1, min(limit, 200)),
            offset=max(0, offset),
        )
        return [
            {
                "id": str(f.id),
                "title": f.description or f"Architectural Risk in {f.target_name}",
                "severity": (f.severity.value if hasattr(f.severity, "value") else str(f.severity)).upper(),
                "type": f.finding_type.value if hasattr(f.finding_type, "value") else str(f.finding_type),
                "score": float(f.score) if f.score is not None else 0.0,
                "target": f.target_id or f.target_name,
                "target_name": f.target_name,
                "graph_node_id": f.graph_node_id,
                "explanation": f.explanation or f.description,
                "evidence": f.evidence or {},
                "recommendations": (
                    f.recommendations
                    if isinstance(f.recommendations, list)
                    else [f.recommendations]
                    if f.recommendations
                    else ["Decompose component into modular sub-services."]
                ),
            }
            for f in findings
        ]

    async def get_risk_summary(self, repository_id: uuid.UUID) -> Dict[str, Any]:
        logger.info("Getting risk summary", repository_id=str(repository_id))
        if not self.session:
            return {"risk_score": 0, "total_findings": 0, "findings_by_severity": {}, "findings_by_type": {}}

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        v_result = await self.session.execute(version_stmt)
        version_id = v_result.scalars().first()
        if not version_id:
            return {"risk_score": 0, "total_findings": 0, "findings_by_severity": {}, "findings_by_type": {}}

        repo = RiskRepository(self.session)
        summary_counts = await repo.get_summary(version_id)
        total_risks = sum(summary_counts.values())
        weighted = sum(
            count * _SEVERITY_WEIGHTS.get(str(sev).lower(), 5)
            for sev, count in summary_counts.items()
        )
        risk_score = min(100, weighted)
        return {
            "risk_score": risk_score,
            "total_findings": total_risks,
            "findings_by_severity": summary_counts,
            "findings_by_type": await repo.count_by_type(version_id),
        }
