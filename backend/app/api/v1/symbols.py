from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db
from app.application.services.symbol_service import SymbolService

router = APIRouter(prefix="/repositories/{repository_id}/symbols", tags=["Symbols"])

def get_symbol_service(db: AsyncSession = Depends(get_db)) -> SymbolService:
    return SymbolService(session=db)

@router.get("")
async def search_symbols(
    repository_id: uuid.UUID,
    query: str = Query(default="", max_length=255),
    service: SymbolService = Depends(get_symbol_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.search_symbols(repository_id, query)

@router.get("/{symbol_id}")
async def get_symbol(
    repository_id: uuid.UUID,
    symbol_id: str,
    service: SymbolService = Depends(get_symbol_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_symbol(repository_id, symbol_id)
