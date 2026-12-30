from typing import Any
from uuid import UUID
from sqlalchemy import select, func, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import RiskFinding
from app.domain.enums import RiskLevel, FindingType

class RiskRepository(BaseRepository[RiskFinding]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, RiskFinding)
    
    async def bulk_upsert(self, findings: list[dict[str, Any]]) -> int:
        if not findings:
            return 0

        bind = self.session.get_bind()
        dialect_name = bind.dialect.name if bind is not None else ""
        if dialect_name == "postgresql":
            stmt = insert(RiskFinding).values(findings).on_conflict_do_nothing()
            result = await self.session.execute(stmt)
            return result.rowcount or 0

        inserted = 0
        for payload in findings:
            self.session.add(RiskFinding(**payload))
            inserted += 1
        await self.session.flush()
        return inserted
    
    async def list_by_repository(
        self,
        version_id: UUID,
        severity: RiskLevel | None,
        finding_type: FindingType | None,
        limit: int,
        offset: int
    ) -> list[RiskFinding]:
        query = select(RiskFinding).where(RiskFinding.repository_version_id == version_id)
        
        if severity:
            query = query.where(RiskFinding.severity == severity)
        if finding_type:
            query = query.where(RiskFinding.finding_type == finding_type)
            
        query = query.order_by(
            RiskFinding.score.desc().nulls_last(), RiskFinding.id.asc()
        ).limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def count_by_type(self, version_id: UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(RiskFinding.finding_type, func.count(RiskFinding.id))
            .where(RiskFinding.repository_version_id == version_id)
            .group_by(RiskFinding.finding_type)
        )
        return {kind.value: count for kind, count in result}

    async def get_summary(self, version_id: UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(RiskFinding.severity, func.count(RiskFinding.id))
            .where(RiskFinding.repository_version_id == version_id)
            .group_by(RiskFinding.severity)
        )
        counts = {}
        for row in result.all():
            sev = row[0].value if hasattr(row[0], 'value') else str(row[0])
            # Fixed: row[1] gets the integer count; row.count would return a built-in method object
            counts[sev] = row[1]
        return counts
        
    async def delete_by_version(self, version_id: UUID) -> int:
        result = await self.session.execute(
            delete(RiskFinding).where(RiskFinding.repository_version_id == version_id)
        )
        return result.rowcount
