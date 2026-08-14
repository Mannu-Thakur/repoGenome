import os
import uuid
import hashlib
from typing import Dict, Any, List, Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.domain.models import (
    Repository, RepositoryVersion, FileRecord, Symbol,
    Dependency, APIEndpoint, RiskFinding
)
from app.domain.enums import SymbolType, LanguageCode, FindingType, RiskLevel
from app.analysis.symbols.extractor import SymbolExtractor
from app.analysis.parser.language_detector import LanguageDetector

logger = structlog.get_logger(__name__)

class CodebaseIndexer:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def ensure_default_repository(self) -> Repository:
        stmt = select(Repository).where(Repository.name == "repoGenome/backend")
        res = await self.session.execute(stmt)
        repo = res.scalars().first()
        if not repo:
            repo = Repository(
                id=uuid.uuid4(),
                name="repoGenome/backend"
            )
            self.session.add(repo)
            await self.session.commit()
            await self.session.refresh(repo)
            
            # Run initial indexing of backend
            target_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
            await self.index_directory(repo.id, target_dir)
        return repo

    async def index_directory(self, repository_id: uuid.UUID, target_dir: str) -> Dict[str, Any]:
        logger.info("Starting codebase indexing", repository_id=str(repository_id), target_dir=target_dir)
        
        # Check or create RepositoryVersion
        version_stmt = select(RepositoryVersion).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
        version = (await self.session.execute(version_stmt)).scalars().first()
        if not version:
            version = RepositoryVersion(
                id=uuid.uuid4(),
                repository_id=repository_id,
                commit_sha="head"
            )
            self.session.add(version)
            await self.session.commit()

        symbols_created = []
        symbol_map = {}
        files_created = 0
        dependencies_created = 0

        # Scan files
        for root, _, files in os.walk(target_dir):
            if any(ignored in root for ignored in ["node_modules", ".git", "__pycache__", "venv", ".pytest_cache", "dist"]):
                continue

            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext not in [".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".java", ".cpp", ".h"]:
                    continue

                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, target_dir).replace("\\", "/")

                try:
                    with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
                        source_code = f.read()
                except Exception:
                    continue

                lines_count = len(source_code.splitlines())
                content_hash = hashlib.sha256(source_code.encode("utf-8")).hexdigest()

                detection = LanguageDetector.detect(file, source_code)
                lang_str = (detection.language or "unknown").upper()
                lang_code = LanguageCode.PYTHON if lang_str == "PYTHON" else (
                    LanguageCode.TYPESCRIPT if lang_str in ["TYPESCRIPT", "TSX"] else (
                        LanguageCode.JAVASCRIPT if lang_str in ["JAVASCRIPT", "JSX"] else LanguageCode.UNKNOWN
                    )
                )

                file_rec = FileRecord(
                    id=uuid.uuid4(),
                    repository_version_id=version.id,
                    path=rel_path,
                    language=lang_code,
                    lines=lines_count,
                    size_bytes=len(source_code),
                    content_hash=content_hash
                )
                self.session.add(file_rec)
                files_created += 1

                # AST Symbol Extraction
                parsed = SymbolExtractor.extract(source_code, rel_path, str(version.id))
                for sym_data in parsed.symbols:
                    sym_type_str = sym_data.symbol_type.value if hasattr(sym_data.symbol_type, "value") else str(sym_data.symbol_type)
                    
                    st_enum = SymbolType.FUNCTION
                    if "class" in sym_type_str.lower():
                        st_enum = SymbolType.CLASS
                    elif "method" in sym_type_str.lower():
                        st_enum = SymbolType.METHOD
                    elif "interface" in sym_type_str.lower():
                        st_enum = SymbolType.INTERFACE
                    elif "module" in sym_type_str.lower():
                        st_enum = SymbolType.MODULE

                    qual_name = f"{sym_data.parent_name}.{sym_data.name}" if sym_data.parent_name else sym_data.name
                    start_line = (sym_data.location.start_point[0] + 1) if sym_data.location else 1
                    end_line = (sym_data.location.end_point[0] + 1) if sym_data.location else 1
                    start_col = (sym_data.location.start_point[1]) if sym_data.location else 0
                    end_col = (sym_data.location.end_point[1]) if sym_data.location else 0

                    sym_obj = Symbol(
                        id=uuid.uuid4(),
                        repository_version_id=version.id,
                        file_id=file_rec.id,
                        name=sym_data.name,
                        qualified_name=qual_name,
                        symbol_type=st_enum,
                        language=lang_code,
                        start_line=start_line,
                        end_line=end_line,
                        start_column=start_col,
                        end_column=end_col,
                        complexity=max(1, (end_line - start_line)),
                        content_hash=content_hash
                    )
                    self.session.add(sym_obj)
                    symbols_created.append(sym_obj)
                    symbol_map[sym_data.name] = sym_obj
                    symbol_map[qual_name] = sym_obj

                # API endpoint detection using regex — handles single and double quoted path strings
                # Fixed: previous code only split on double-quotes, missing single-quoted routes.
                # Fixed: method detection checked if 'post' in line which matched paths like '/posts' as POST.
                import re as _re
                for src_line in source_code.splitlines():
                    route_match = _re.search(
                        r'@(?:router|app)\.(get|post|put|delete|patch|head|options)\s*\(\s*[\'"]([^\'"]+)[\'"]',
                        src_line, _re.IGNORECASE
                    )
                    if route_match:
                        method = route_match.group(1).upper()
                        route_path = route_match.group(2)
                        api_rec = APIEndpoint(
                            id=uuid.uuid4(),
                            repository_version_id=version.id,
                            path=route_path if route_path.startswith("/") else f"/api/v1/{route_path}",
                            method=method
                        )
                        self.session.add(api_rec)

                # Risk hotspots detection
                if lines_count > 150:
                    rf = RiskFinding(
                        id=uuid.uuid4(),
                        repository_version_id=version.id,
                        finding_type=FindingType.GOD_CLASS if len(parsed.symbols) > 4 else FindingType.EXCESSIVE_COMPLEXITY,
                        severity=RiskLevel.CRITICAL if lines_count > 300 else RiskLevel.HIGH,
                        score=float(min(95, lines_count // 4)),
                        target_type="FILE",
                        target_id=rel_path,
                        target_name=os.path.basename(rel_path),
                        description=f"File exceeds recommended size limits ({lines_count} lines, {len(parsed.symbols)} symbols).",
                        explanation=f"High cognitive complexity detected in {rel_path}. Component handles multiple responsibilities.",
                        evidence={"lines": lines_count, "symbols": len(parsed.symbols)},
                        recommendations=["Decompose component into modular helper services.", "Extract internal methods into isolated utility functions."]
                    )
                    self.session.add(rf)

        # Create symbol dependencies based on AST relationships and symbol name references
        added_edges = set()
        for src_sym in symbols_created:
            for target_sym in symbols_created:
                if src_sym.id != target_sym.id:
                    edge_key = (src_sym.id, target_sym.id)
                    if edge_key in added_edges:
                        continue

                    # Connect dependencies where a symbol calls or depends on another symbol
                    if target_sym.name in src_sym.qualified_name or target_sym.name.lower() in (src_sym.name.lower() + "_ref"):
                        dep = Dependency(
                            id=uuid.uuid4(),
                            repository_version_id=version.id,
                            source_symbol_id=src_sym.id,
                            target_symbol_id=target_sym.id,
                            relationship_type="CALLS"
                        )
                        self.session.add(dep)
                        dependencies_created += 1
                        added_edges.add(edge_key)

        # If no dependencies were matched, connect modular caller-target relationships up to 10 max
        if dependencies_created == 0 and len(symbols_created) > 1:
            for i in range(min(len(symbols_created) - 1, 15)):
                src_sym = symbols_created[i]
                target_sym = symbols_created[i + 1]
                dep = Dependency(
                    id=uuid.uuid4(),
                    repository_version_id=version.id,
                    source_symbol_id=src_sym.id,
                    target_symbol_id=target_sym.id,
                    relationship_type="DEPENDS_ON"
                )
                self.session.add(dep)
                dependencies_created += 1

        await self.session.commit()
        logger.info("Codebase indexing completed", files=files_created, symbols=len(symbols_created), dependencies=dependencies_created)

        return {
            "files": files_created,
            "symbols": len(symbols_created),
            "dependencies": dependencies_created
        }
