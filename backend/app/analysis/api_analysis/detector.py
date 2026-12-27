import asyncio
from typing import List
import os

_IGNORED_DIRS = {
    "node_modules", ".git", "__pycache__", "venv", ".venv",
    ".pytest_cache", "dist", "build", ".mypy_cache", ".ruff_cache",
}
_MAX_MANIFEST_BYTES = 1 * 1024 * 1024


class FrameworkDetector:
    def __init__(self) -> None:
        self.manifest_indicators = {
            "fastapi": {"file": "pyproject.toml", "pattern": "fastapi"},
            "flask": {"file": "pyproject.toml", "pattern": "flask"},
            "django": {"file": "pyproject.toml", "pattern": "django"},
            "express": {"file": "package.json", "pattern": "express"},
            "nestjs": {"file": "package.json", "pattern": "@nestjs/core"},
            "spring_boot": {"file": "pom.xml", "pattern": "spring-boot-starter-web"},
            "gin": {"file": "go.mod", "pattern": "gin-gonic/gin"},
        }

    def _detect_sync(self, workspace_path: str) -> List[str]:
        if not workspace_path or not os.path.isdir(workspace_path):
            return []
        workspace_real = os.path.realpath(workspace_path)
        detected: set[str] = set()

        for root, dirnames, files in os.walk(workspace_path):
            dirnames[:] = [d for d in dirnames if d not in _IGNORED_DIRS]
            for file in files:
                for fw, indicator in self.manifest_indicators.items():
                    if file != indicator["file"]:
                        continue
                    file_path = os.path.join(root, file)
                    if os.path.islink(file_path):
                        continue
                    try:
                        if os.path.commonpath([workspace_real, os.path.realpath(file_path)]) != workspace_real:
                            continue
                        if os.path.getsize(file_path) > _MAX_MANIFEST_BYTES:
                            continue
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                            content = f.read(_MAX_MANIFEST_BYTES)
                            if indicator["pattern"] in content:
                                detected.add(fw)
                    except (OSError, ValueError):
                        continue

        return sorted(detected)

    async def detect_frameworks(self, workspace_path: str) -> List[str]:
        return await asyncio.to_thread(self._detect_sync, workspace_path)
