from typing import Any
import uuid
from app.domain.enums import LanguageCode, SymbolType
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


def _map_lang(lang_str: str) -> LanguageCode:
    normalized = (lang_str or "unknown").lower()
    try:
        return LanguageCode(normalized)
    except ValueError:
        if normalized == "tsx":
            return LanguageCode.TYPESCRIPT
        if normalized == "jsx":
            return LanguageCode.JAVASCRIPT
        return LanguageCode.UNKNOWN


def _map_symbol_type(type_str: str) -> SymbolType:
    low = (type_str or "").lower()
    if low == "struct":
        return SymbolType.CLASS
    try:
        return SymbolType(low)
    except ValueError:
        return SymbolType.FUNCTION


class SymbolExtractionStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        parsed_files: dict[str, Any] = context.data.get("ast") or {}
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        file_hashes: dict[str, str] = context.data.get("file_hashes") or {}
        languages: dict[str, str] = context.data.get("languages") or {}
        session = context.data.get("db_session")
        version_id = context.repository_version_id

        extracted_symbols: list[dict[str, Any]] = []
        file_id_map: dict[str, uuid.UUID] = {}
        symbol_id_map: dict[str, uuid.UUID] = {}

        if session is not None and version_id:
            from app.domain.models import FileRecord, Symbol

            version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
            for rel_path, source_code in file_sources.items():
                f_id = uuid.uuid4()
                f_rec = FileRecord(
                    id=f_id,
                    repository_version_id=version_uuid,
                    path=rel_path,
                    language=_map_lang(languages.get(rel_path, "unknown")),
                    lines=len(source_code.splitlines()),
                    size_bytes=len(source_code.encode("utf-8")),
                    content_hash=file_hashes.get(rel_path, ""),
                )
                session.add(f_rec)
                file_id_map[rel_path] = f_id

        for rel_path, parsed in parsed_files.items():
            raw_syms = getattr(parsed, "symbols", []) or []
            lang_code = _map_lang(languages.get(rel_path, "unknown"))
            content_hash = file_hashes.get(rel_path, "")

            for sym in raw_syms:
                sym_type_raw = sym.symbol_type.value if hasattr(sym.symbol_type, "value") else str(sym.symbol_type)
                parent = getattr(sym, "parent_name", None)
                qual_name = f"{parent}.{sym.name}" if parent else sym.name
                loc = getattr(sym, "location", None)
                start_line = (loc.start_point[0] + 1) if loc else 1
                end_line = (loc.end_point[0] + 1) if loc else start_line
                start_col = loc.start_point[1] if loc else 0
                end_col = loc.end_point[1] if loc else 0
                sym_id = uuid.uuid4()

                sym_signature = getattr(sym, "signature", None)
                sym_entry = {
                    "id": sym_id,
                    "name": sym.name,
                    "qualified_name": qual_name,
                    "default_export": bool(getattr(sym, "attributes", {}).get("default_export")),
                    "symbol_type": _map_symbol_type(sym_type_raw),
                    "file_path": rel_path,
                    "language": lang_code,
                    "start_line": start_line,
                    "end_line": end_line,
                    "start_column": start_col,
                    "end_column": end_col,
                    "complexity": max(1, end_line - start_line),
                    "signature": str(sym_signature)[:2000] if sym_signature else None,
                    "content_hash": content_hash,
                }
                extracted_symbols.append(sym_entry)
                symbol_id_map[f"{rel_path}:{qual_name}"] = sym_id
                symbol_id_map[qual_name] = sym_id
                symbol_id_map[sym.name] = sym_id

                if session is not None and version_id and rel_path in file_id_map:
                    from app.domain.models import Symbol

                    version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
                    session.add(
                        Symbol(
                            id=sym_id,
                            repository_version_id=version_uuid,
                            file_id=file_id_map[rel_path],
                            name=sym.name,
                            qualified_name=qual_name,
                            symbol_type=sym_entry["symbol_type"],
                            language=lang_code,
                            start_line=start_line,
                            end_line=end_line,
                            start_column=start_col,
                            end_column=end_col,
                            complexity=sym_entry["complexity"],
                            signature=sym_entry["signature"],
                            content_hash=content_hash,
                        )
                    )

        if session is not None and version_id:
            await session.flush()

        context.data["symbols"] = extracted_symbols
        context.data["file_id_map"] = file_id_map
        context.data["symbol_id_map"] = symbol_id_map
        return StageResult(success=True, message=f"Extracted {len(extracted_symbols)} symbols")
