from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db
from app.domain.models import ApiEndpoint, DatabaseEntity, Repository, RepositoryVersion, Symbol, Dependency, FileRecord

router = APIRouter(prefix="/repositories/{repository_id}/graph", tags=["Graph"])

@router.get("/summary")
async def get_graph_summary(
    repository_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, int]:
    await ensure_repository_access(db, repository_id, current_user)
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
async def get_graph_nodes(
    repository_id: uuid.UUID,
    limit: int = Query(default=1000, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    include_previous: bool = False,
    version_id: uuid.UUID | None = None,
    focus_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    version_stmt = (
        select(RepositoryVersion.id)
        .join(Repository, RepositoryVersion.repository_id == Repository.id)
        .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
        .order_by(RepositoryVersion.created_at.desc())
    )
    if version_id is not None:
        version_stmt = version_stmt.where(RepositoryVersion.id == version_id)
        if await db.scalar(version_stmt) is None:
            raise HTTPException(status_code=404, detail="Graph version unavailable")
    else:
        version_id = await db.scalar(version_stmt.limit(1))

    if not version_id:
        return {"nodes": [], "edges": [], "total_nodes": 0, "total_edges": 0, "truncated": False}

    total_nodes = (await db.execute(
        select(func.count(Symbol.id)).where(Symbol.repository_version_id == version_id)
    )).scalar() or 0
    total_edges = (await db.execute(
        select(func.count(Dependency.id)).where(Dependency.repository_version_id == version_id)
    )).scalar() or 0

    # Use the same stable ordering for the page and the cross-page edge queries.
    sym_stmt = select(Symbol).where(Symbol.repository_version_id == version_id)
    if focus_id is not None:
        sym_stmt = sym_stmt.order_by((Symbol.id == focus_id).desc())
    sym_stmt = (
        sym_stmt.order_by(Symbol.name.asc(), Symbol.id.asc())
        .offset(offset)
        .limit(limit)
    )
    symbols = list((await db.execute(sym_stmt)).scalars().all())
    # For incremental loads, include edges joining the new page to earlier pages.
    # Use ordered subqueries instead of a quadratic number of IN-list queries.
    page = sym_stmt.with_only_columns(Symbol.id).cte("page")
    visible = (
        sym_stmt.with_only_columns(Symbol.id, Symbol.name).offset(0).limit(offset + limit)
        if include_previous and offset else sym_stmt.with_only_columns(Symbol.id, Symbol.name)
    ).cte("visible")
    src = visible.alias("src")
    dst = visible.alias("dst")
    dep_stmt = (
        select(Dependency, src.c.name, dst.c.name)
        .select_from(Dependency)
        .join(src, src.c.id == Dependency.source_symbol_id)
        .join(dst, dst.c.id == Dependency.target_symbol_id)
        .where(Dependency.repository_version_id == version_id)
    )
    if include_previous and offset:
        dep_stmt = dep_stmt.where(
            Dependency.source_symbol_id.in_(select(page.c.id))
            | Dependency.target_symbol_id.in_(select(page.c.id))
        )
    deps = (await db.execute(dep_stmt)).all()

    handlers = set((await db.scalars(
        select(ApiEndpoint.handler_symbol_id).where(
            ApiEndpoint.repository_version_id == version_id,
            ApiEndpoint.handler_symbol_id.in_(select(page.c.id)),
        )
    )).all())
    entities = set((await db.scalars(
        select(DatabaseEntity.symbol_id).where(
            DatabaseEntity.repository_version_id == version_id,
            DatabaseEntity.symbol_id.in_(select(page.c.id)),
        )
    )).all())

    # Map file records for file paths
    file_ids = list(set([s.file_id for s in symbols if s.file_id]))
    files_map = {}
    if file_ids:
        chunk_size = 400
        for start in range(0, len(file_ids), chunk_size):
            f_chunk = file_ids[start : start + chunk_size]
            files_stmt = select(FileRecord).where(
                FileRecord.repository_version_id == version_id, FileRecord.id.in_(f_chunk)
            )
            for f in (await db.execute(files_stmt)).scalars().all():
                files_map[f.id] = f.path

    from collections import defaultdict

    incoming_map = defaultdict(list)
    outgoing_map = defaultdict(list)

    edges = []
    for d, source_name, target_name in deps:
        src_id = str(d.source_symbol_id)
        tgt_id = str(d.target_symbol_id)
        rel_type = d.relationship_type.value if hasattr(d.relationship_type, 'value') else str(d.relationship_type)

        edges.append({
            "id": str(d.id),
            "source": src_id,
            "target": tgt_id,
            "type": rel_type
        })
        incoming_map[tgt_id].append({
            "id": src_id,
            "name": source_name,
            "type": rel_type
        })
        outgoing_map[src_id].append({
            "id": tgt_id,  # Fixed: was src_id causing self-loop in NodeInspector
            "name": target_name,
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
            "filePath": file_path,
            "isApiHandler": s.id in handlers,
            "isDatabaseEntity": s.id in entities,
            "lineNumbers": f"{s.start_line}-{s.end_line}",
            "incoming": incoming_map.get(sid, []),
            "outgoing": outgoing_map.get(sid, [])
        })

    return {
        "version_id": str(version_id),
        "nodes": nodes,
        "edges": edges,
        "total_nodes": total_nodes,
        "total_edges": total_edges,
        "truncated": (offset + len(nodes)) < total_nodes,
    }

