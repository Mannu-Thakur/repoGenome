import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.infrastructure.postgres.session import get_db
from app.domain.models import RepositoryVersion, Symbol, Dependency, FileRecord

router = APIRouter(prefix="/repositories/{repository_id}/graph", tags=["Graph"])

@router.get("/summary")
async def get_graph_summary(repository_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
    version_id = (await db.execute(version_stmt)).scalars().first()
    
    if not version_id:
        return {"nodes": 0, "edges": 0}

    nodes_count = (await db.execute(
        select(func.count(Symbol.id)).where(Symbol.repository_version_id == version_id)
    )).scalar() or 0

    edges_count = (await db.execute(
        select(func.count(Dependency.id)).where(Dependency.repository_version_id == version_id)
    )).scalar() or 0

    return {"nodes": nodes_count, "edges": edges_count}

@router.get("/nodes")
async def get_graph_nodes(repository_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
    version_id = (await db.execute(version_stmt)).scalars().first()
    
    if not version_id:
        return {"nodes": [], "edges": []}

    sym_stmt = select(Symbol).where(Symbol.repository_version_id == version_id).limit(1000)
    symbols = list((await db.execute(sym_stmt)).scalars().all())

    dep_stmt = select(Dependency).where(Dependency.repository_version_id == version_id).limit(2000)
    deps = list((await db.execute(dep_stmt)).scalars().all())

    # Map file records for file paths
    file_ids = list(set([s.file_id for s in symbols if s.file_id]))
    files_map = {}
    if file_ids:
        files_stmt = select(FileRecord).where(FileRecord.id.in_(file_ids))
        file_recs = list((await db.execute(files_stmt)).scalars().all())
        files_map = {f.id: f.path for f in file_recs}

    symbol_dict = {str(s.id): s for s in symbols}

    edges = [
        {
            "id": str(d.id),
            "source": str(d.source_symbol_id),
            "target": str(d.target_symbol_id),
            "type": d.relationship_type
        }
        for d in deps
        if str(d.source_symbol_id) in symbol_dict and str(d.target_symbol_id) in symbol_dict
    ]

    nodes = []
    for s in symbols:
        sid = str(s.id)
        inc = [
            {"id": str(d.source_symbol_id), "name": symbol_dict[str(d.source_symbol_id)].name if str(d.source_symbol_id) in symbol_dict else "Caller", "type": d.relationship_type}
            for d in deps if str(d.target_symbol_id) == sid
        ]
        outg = [
            {"id": str(d.target_symbol_id), "name": symbol_dict[str(d.target_symbol_id)].name if str(d.target_symbol_id) in symbol_dict else "Target", "type": d.relationship_type}
            for d in deps if str(d.source_symbol_id) == sid
        ]
        
        nodes.append({
            "id": sid,
            "label": s.name,
            "name": s.name,
            "type": (s.symbol_type.value if hasattr(s.symbol_type, 'value') else str(s.symbol_type)).capitalize(),
            "filePath": files_map.get(s.file_id, "backend/app"),
            "lineNumbers": f"{s.start_line}-{s.end_line}",
            "incoming": inc,
            "outgoing": outg
        })

    return {"nodes": nodes, "edges": edges}

