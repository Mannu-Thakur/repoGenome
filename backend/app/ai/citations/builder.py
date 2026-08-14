import structlog
import re
from typing import List
from app.ai.citations.models import Citation, Evidence

logger = structlog.get_logger(__name__)

class CitationBuilder:
    def __init__(self) -> None:
        pass

    def build_citations(self, answer: str) -> List[Citation]:
        logger.info("Building citations from answer")
        citations = []
        
        # Regex to find [filename:start-end]
        pattern = r'\[([^\]]+):(\d+)-(\d+)\]'
        matches = re.finditer(pattern, answer)
        
        for match in matches:
            file_path = match.group(1)
            start = int(match.group(2))
            end = int(match.group(3))
            
            ev = Evidence(
                file_path=file_path,
                line_start=start,
                line_end=end,
                content_snippet="<extracted_from_answer>"
            )
            citations.append(Citation(claim=match.group(0), evidence=[ev]))
            
        return citations
