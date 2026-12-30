"""Language detector module."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class LanguageDetectionResult:
    language: str
    confidence: float
    is_binary: bool


class LanguageDetector:
    EXTENSIONS: dict[str, str] = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".mts": "typescript",
        ".cts": "typescript",
        ".java": "java",
        ".go": "go",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".hh": "cpp",
        ".hxx": "cpp",
        ".c": "c",
        ".hpp": "cpp",
        ".h": "c",
    }

    BINARY_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".tar", ".gz", ".pyc", ".class"}

    @classmethod
    def detect(cls, file_path: str, content: Optional[str] = None) -> LanguageDetectionResult:
        import os
        _, ext = os.path.splitext(file_path)
        ext = ext.lower()

        if ext in cls.BINARY_EXTENSIONS or (content and "\x00" in content):
            return LanguageDetectionResult(language="unknown", confidence=1.0, is_binary=True)

        lang = cls.EXTENSIONS.get(ext)
        if lang:
            return LanguageDetectionResult(language=lang, confidence=0.9, is_binary=False)

        if content:
            if content.startswith("#!/usr/bin/env python") or content.startswith("#!/usr/bin/python"):
                return LanguageDetectionResult(language="python", confidence=0.8, is_binary=False)
            if content.startswith("#!/usr/bin/env node") or content.startswith("#!/usr/bin/node"):
                return LanguageDetectionResult(language="javascript", confidence=0.8, is_binary=False)

        return LanguageDetectionResult(language="unknown", confidence=0.0, is_binary=False)
