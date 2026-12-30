"""Resolve internal module references consistently for import and call edges."""

import posixpath
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from app.analysis.parser.language_detector import LanguageDetector


def language_family(path: str) -> str:
    language = LanguageDetector.detect(path).language
    return {"typescript": "javascript", "c": "cpp"}.get(language, language)


class ModuleIndex:
    """Retain collisions so that ambiguous paths never depend on file traversal order."""

    def __init__(self, files: Iterable[str]) -> None:
        self._paths: dict[tuple[str, str], set[str]] = defaultdict(set)
        self._suffixes: dict[tuple[str, str], set[str]] = defaultdict(set)
        for file in files:
            path = posixpath.normpath(file.replace("\\", "/"))
            family = language_family(path)
            stem = posixpath.splitext(path)[0]
            keys = {path, stem}
            if posixpath.basename(stem) in ("__init__", "index"):
                keys.add(posixpath.dirname(stem))
            for key in keys:
                self._paths[family, key].add(file)
                while "/" in key:
                    key = key.split("/", 1)[1]
                    self._suffixes[family, key].add(file)

    def resolve(self, source: str, module: str) -> str | None:
        if not module:
            return None
        family = language_family(source)
        base = posixpath.dirname(source.replace("\\", "/"))
        relative = module.startswith(".")
        if family == "python":
            name = module.lstrip(".")
            for _ in range(len(module) - len(name) - 1):
                base = posixpath.join(base, "..")
            module = name.replace(".", "/")
        elif family == "java":
            module = module.replace(".", "/")

        if relative or family == "cpp":
            key = posixpath.normpath(posixpath.join(base, module))
            files = self._paths.get((family, key))
            if not files and family == "javascript" and key.endswith(".js"):
                # TS with ESM output often imports the emitted .js path.
                files = self._paths.get((family, key[:-3]))
            if relative or files:
                return next(iter(files)) if files and len(files) == 1 else None

        files = self._paths.get((family, module))
        if not files and family != "javascript":
            files = self._suffixes.get((family, module))
        return next(iter(files)) if files and len(files) == 1 else None


def resolve_submodule(index: ModuleIndex, source: str, module: str, name: str) -> str | None:
    if language_family(source) != "python" or name == "*":
        return None
    separator = "" if module.endswith(".") else "."
    return index.resolve(source, f"{module}{separator}{name}")


def imported_targets(
    imp: dict[str, Any], index: ModuleIndex, symbols: dict[str, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """Resolve explicit names individually. Use a representative only for module imports."""
    source = imp["source_file"]
    module = imp["module"]
    target = index.resolve(source, module)
    candidates = symbols.get(target, []) if target and target != source else []
    names = set(imp.get("names") or [])
    has_default = "default" in (imp.get("aliases") or {}).values()
    if not names or "*" in names:
        if has_default:
            return [s for s in candidates if s.get("default_export")]
        return candidates[:1]
    matched = [
        s for s in candidates
        if s["name"] in names or (has_default and s.get("default_export"))
    ]
    for name in names - {s["name"] for s in matched}:
        path = resolve_submodule(index, source, module, name)
        if path and path != source:
            matched.extend(symbols.get(path, [])[:1])
    return matched
