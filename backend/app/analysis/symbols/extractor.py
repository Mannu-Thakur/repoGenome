"""Symbol extractor."""
import structlog

from app.analysis.parser.language_detector import LanguageDetector
from app.analysis.parser.registry import get_analyzer
from app.analysis.symbols.models import ParsedFile

# Ensure all analyzers are registered
import app.analysis.languages.python_analyzer  # noqa
import app.analysis.languages.typescript_analyzer  # noqa
import app.analysis.languages.javascript_analyzer  # noqa
import app.analysis.languages.java_analyzer  # noqa
import app.analysis.languages.go_analyzer  # noqa
import app.analysis.languages.cpp_analyzer  # noqa

logger = structlog.get_logger(__name__)


class SymbolExtractor:
    @classmethod
    def extract(cls, source_code: str, file_path: str, repo_version_id: str) -> ParsedFile:
        detection = LanguageDetector.detect(file_path, source_code)
        
        if detection.is_binary or detection.language == "unknown":
            logger.info("skipped_file", file_path=file_path, reason="binary or unknown language")
            return ParsedFile(
                file_path=file_path,
                repo_version_id=repo_version_id,
                language=detection.language,
                symbols=[],
                imports=[],
                calls=[],
            )

        try:
            analyzer = get_analyzer(detection.language)
        except ValueError as e:
            logger.warning("analyzer_not_found", language=detection.language, error=str(e))
            return ParsedFile(
                file_path=file_path,
                repo_version_id=repo_version_id,
                language=detection.language,
                symbols=[],
                imports=[],
                calls=[],
            )

        parsed_successfully = False
        try:
            tree = analyzer.parse(source_code, file_path)
            if tree is not None:
                symbols = analyzer.extract_symbols(tree, source_code, file_path, repo_version_id)
                imports = analyzer.extract_imports(tree, source_code, file_path)
                calls = analyzer.extract_calls(tree, source_code, file_path)
                parsed_successfully = not tree.root_node.has_error
            else:
                symbols, imports, calls = [], [], []
        except Exception as e:
            logger.error("extraction_failed", file_path=file_path, error=str(e))
            symbols = []
            imports = []
            calls = []

        return ParsedFile(
            file_path=file_path,
            repo_version_id=repo_version_id,
            language=detection.language,
            symbols=symbols,
            imports=imports,
            calls=calls,
            parsed_successfully=parsed_successfully,
        )
