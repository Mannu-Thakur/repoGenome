from typing import Any
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import FileRecord
from app.domain.enums import LanguageCode

class FileRepository(BaseRepository[FileRecord]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, FileRecord)
    
    async def bulk_upsert(self, files: list[dict[str, Any]]) -> int:
        if not files:
            return 0
            
        stmt = insert(FileRecord).values(files)
        stmt = stmt.on_conflict_do_update(
            index_elements=['repository_version_id', 'path'],
            set_={
                'content_hash': stmt.excluded.content_hash,
                'language': stmt.excluded.language,
                'size_bytes': stmt.excluded.size_bytes,
                'lines': stmt.excluded.lines,
            }
        )
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def get_by_path(self, version_id: UUID, path: str) -> FileRecord | None:
        result = await self.session.execute(
            select(FileRecord)
            .where(FileRecord.repository_version_id == version_id)
            .where(FileRecord.path == path)
        )
        return result.scalar_one_or_none()
    
    async def get_changed_since(self, version_id: UUID, content_hashes: dict[str, str]) -> list[FileRecord]:
        # This implementation requires querying all current files for the version and comparing.
        # Alternatively we pass in the paths and hashes to compare against the DB records.
        result = await self.session.execute(
            select(FileRecord).where(FileRecord.repository_version_id == version_id)
        )
        current_files = list(result.scalars().all())
        
        changed_files = []
        for file in current_files:
            if file.path not in content_hashes or content_hashes[file.path] != file.content_hash:
                changed_files.append(file)
                
        return changed_files
    
    async def list_by_language(self, version_id: UUID, language: LanguageCode) -> list[FileRecord]:
        result = await self.session.execute(
            select(FileRecord)
            .where(FileRecord.repository_version_id == version_id)
            .where(FileRecord.language == language)
        )
        return list(result.scalars().all())
    
    async def count_by_version(self, version_id: UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(FileRecord.language, func.count(FileRecord.id))
            .where(FileRecord.repository_version_id == version_id)
            .group_by(FileRecord.language)
        )
        counts = {}
        for row in result.all():
            lang = row[0].value if hasattr(row[0], 'value') else str(row[0])
            # Fixed: row[1] gets the integer count; row.count would return a built-in method object
            counts[lang] = row[1]
        return counts
