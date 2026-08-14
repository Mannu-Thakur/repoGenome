import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.infrastructure.postgres.session import get_db
from app.domain.models import Repository, RepositoryVersion, Symbol, Dependency, FileRecord

router = APIRouter(prefix="/repositories/{repository_id}/graph", tags=["Graph"])

@router.get("/summary")
async def get_graph_summary(repository_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    version_stmt = (
        select(RepositoryVersion.id)
        .join(Repository, RepositoryVersion.repository_id == Repository.id)
        .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
        .order_by(RepositoryVersion.created_at.desc())
    )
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
    version_stmt = (
        select(RepositoryVersion.id)
        .join(Repository, RepositoryVersion.repository_id == Repository.id)
        .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
        .order_by(RepositoryVersion.created_at.desc())
    )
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

    from collections import defaultdict

    incoming_map = defaultdict(list)
    outgoing_map = defaultdict(list)

    edges = []
    for d in deps:
        src_id = str(d.source_symbol_id)
        tgt_id = str(d.target_symbol_id)
        rel_type = d.relationship_type.value if hasattr(d.relationship_type, 'value') else str(d.relationship_type)

        if src_id in symbol_dict and tgt_id in symbol_dict:
            edges.append({
                "id": str(d.id),
                "source": src_id,
                "target": tgt_id,
                "type": rel_type
            })
            incoming_map[tgt_id].append({
                "id": src_id,
                "name": symbol_dict[src_id].name,
                "type": rel_type
            })
            outgoing_map[src_id].append({
                "id": tgt_id,  # Fixed: was src_id causing self-loop in NodeInspector
                "name": symbol_dict[tgt_id].name,
                "type": rel_type
            })

    nodes = []
    for s in symbols:
        sid = str(s.id)
        file_path = files_map.get(s.file_id, "") if s.file_id else ""

        nodes.append({
            "id": sid,
            "label": s.name,
            "name": s.name,
            "type": (s.symbol_type.value if hasattr(s.symbol_type, 'value') else str(s.symbol_type)).capitalize(),
            "filePath": file_path or f"src/{s.name.lower()}.py",
            "lineNumbers": f"{s.start_line}-{s.end_line}",
            "incoming": incoming_map.get(sid, []),
            "outgoing": outgoing_map.get(sid, [])
        })

    return {"nodes": nodes, "edges": edges}

