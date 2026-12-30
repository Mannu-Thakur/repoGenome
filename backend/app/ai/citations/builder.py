from typing import Any
import re
from typing import Dict, List, Optional
import structlog
from app.ai.citations.models import Citation, Evidence

logger = structlog.get_logger(__name__)

_CITATION_RE = re.compile(r'\[([^\[\]:]+):(\d+)(?:-(\d+))?\]')


class CitationBuilder:
    def __init__(self) -> None:
        self._max_snippet_chars = 240

    def _extract_surrounding_snippet(self, answer: str, start_idx: int, end_idx: int) -> str:
        line_start = answer.rfind("\n", 0, start_idx)
        line_end = answer.find("\n", end_idx)
        raw = answer[line_start + 1 : len(answer) if line_end == -1 else line_end].strip()
        if len(raw) > self._max_snippet_chars:
            return raw[: self._max_snippet_chars - 3].rstrip() + "..."
        return raw

    def build_citations(
        self,
        answer: str,
        code_snippets: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Citation]:
        logger.info("Building citations from answer")
        snippet_lookup: Dict[tuple[str, int], str] = {}
        for item in code_snippets or []:
            fp = str(item.get("file_path") or "")
            ls = item.get("line_start")
            content = str(item.get("content") or "")
            if fp and isinstance(ls, int) and content:
                snippet_lookup[(fp, ls)] = content

        citations: List[Citation] = []
        seen: set[tuple[str, int, int]] = set()
        for match in _CITATION_RE.finditer(answer):
            file_path = match.group(1).strip()
            start = int(match.group(2))
            end = int(match.group(3)) if match.group(3) else start
            if end < start:
                start, end = end, start
            key = (file_path, start, end)
            if key in seen:
                continue
            seen.add(key)

            snippet = snippet_lookup.get((file_path, start)) or self._extract_surrounding_snippet(
                answer, match.start(), match.end()
            )
            ev = Evidence(
                file_path=file_path,
                line_start=start,
                line_end=end,
                content_snippet=snippet,
            )
            citations.append(Citation(claim=match.group(0), evidence=[ev]))

        return citations
