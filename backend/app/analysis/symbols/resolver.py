"""Symbol Resolver."""
import structlog
from typing import Optional

from app.analysis.symbols.models import ImportRelation, ParsedFile, ResolutionStatus

logger = structlog.get_logger(__name__)


class SymbolResolver:
    def __init__(self, available_files: set[str], package_names: set[str]) -> None:
        self.available_files = available_files
        self.package_names = package_names

    def resolve_imports(self, parsed_file: ParsedFile) -> list[ImportRelation]:
        resolved_imports = []
        for imp in parsed_file.imports:
            status = self._resolve_single_import(imp)
            imp.resolution_status = status
            resolved_imports.append(imp)
        return resolved_imports

    def _resolve_single_import(self, imp: ImportRelation) -> ResolutionStatus:
        if not imp.target_module:
            return ResolutionStatus.UNRESOLVED

        # Check if it matches an exact file via simple heuristics
        # This is a naive resolution; actual resolution needs language-specific module resolution rules
        possible_paths = [
            f"{imp.target_module.replace('.', '/')}.py",
            f"{imp.target_module.replace('.', '/')}/__init__.py",
            f"{imp.target_module}.ts",
            f"{imp.target_module}.js",
        ]
        
        for path in possible_paths:
            # Check suffix since available files might be absolute paths or full repo paths
            if any(f.endswith(path) for f in self.available_files):
                return ResolutionStatus.RESOLVED

        # External packages
        base_module = imp.target_module.split('.')[0]
        if base_module in self.package_names:
            return ResolutionStatus.EXTERNAL

        return ResolutionStatus.UNRESOLVED
