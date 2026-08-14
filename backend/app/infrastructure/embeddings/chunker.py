from app.analysis.symbols.models import ParsedFile, Symbol

class SemanticChunker:
    def chunk_file(self, parsed_file: ParsedFile, source_code: str) -> list[dict]:
        chunks = []
        for symbol in parsed_file.symbols:
            lines = source_code.splitlines()
            start = max(0, symbol.start_line - 1)
            end = min(len(lines), symbol.end_line)
            content = '\n'.join(lines[start:end])
            import hashlib
            content_hash = hashlib.sha256(content.encode()).hexdigest()
            chunks.append({
                'source_type': symbol.symbol_type.value,
                'source_id': symbol.id,
                'content': content,
                'content_hash': content_hash,
                'metadata': {
                    'file_path': parsed_file.file_path,
                    'start_line': symbol.start_line,
                    'end_line': symbol.end_line,
                    'language': symbol.language.value,
                    'qualified_name': symbol.qualified_name,
                }
            })
        return chunks
