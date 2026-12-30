from typing import Any
import hashlib
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

from app.analysis.symbols.models import ParsedFile, Symbol


class SemanticChunker:
    def chunk_file(self, parsed_file: ParsedFile | SimpleNamespace, source_code: str) -> list[dict[str, Any]]:
        chunks = []
        lines = source_code.splitlines()
        for symbol in parsed_file.symbols:
            if isinstance(symbol, Symbol):
                location = symbol.location
                first = location.start_point[0] + 1
                end_row, end_column = location.end_point
                last = max(first, end_row + int(end_column > 0))
                qualified = ".".join(filter(None, [symbol.parent_name, symbol.name]))
                language = parsed_file.language
                # A parsed symbol may not have been assigned a database UUID yet.
                identity = (symbol.repo_version_id, symbol.file_path, location.start_byte, qualified)
                source_id = symbol.attributes.get("id") or str(uuid5(NAMESPACE_URL, repr(identity)))
            else:
                first, last = symbol.start_line, symbol.end_line
                language = symbol.language
                qualified = symbol.qualified_name
                source_id = symbol.id

            content = "\n".join(lines[max(0, first - 1):max(0, last)])
            chunks.append({
                "source_type": getattr(symbol.symbol_type, "value", symbol.symbol_type),
                "source_id": source_id,
                "content": content,
                "content_hash": hashlib.sha256(content.encode()).hexdigest(),
                "metadata": {
                    "file_path": parsed_file.file_path,
                    "start_line": first,
                    "end_line": last,
                    "language": getattr(language, "value", language),
                    "qualified_name": qualified,
                },
            })
        return chunks
