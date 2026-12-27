import asyncio
from typing import List
import os

_IGNORED_DIRS = {
    "node_modules", ".git", "__pycache__", "venv", ".venv",
    ".pytest_cache", "dist", "build", ".mypy_cache", ".ruff_cache",
}
_MAX_MANIFEST_BYTES = 1 * 1024 * 1024


class DatabaseDetector:
    def __init__(self) -> None:
        self.orm_indicators = {
            "sqlalchemy": {"file": "pyproject.toml", "pattern": "sqlalchemy"},
            "prisma": {"file": "schema.prisma", "pattern": "datasource db"},
            "hibernate": {"file": "pom.xml", "pattern": "hibernate"},
            "gorm": {"file": "go.mod", "pattern": "gorm.io/gorm"},
        }

    def _detect_sync(self, workspace_path: str) -> List[str]:
        if not workspace_path or not os.path.isdir(workspace_path):
            return []
        workspace_real = os.path.realpath(workspace_path)
        detected: set[str] = set()

        for root, dirnames, files in os.walk(workspace_path):
            dirnames[:] = [d for d in dirnames if d not in _IGNORED_DIRS]
            for file in files:
                for fw, indicator in self.orm_indicators.items():
                    if file != indicator["file"]:
                        continue
                    file_path = os.path.join(root, file)
                    if os.path.islink(file_path):
                        continue
                    try:
                        if os.path.commonpath([workspace_real, os.path.realpath(file_path)]) != workspace_real:
                            continue
                    except ValueError:
                        continue
                    if indicator["file"] == "schema.prisma":
                        detected.add("prisma")
                        continue
                    try:
                        if os.path.getsize(file_path) > _MAX_MANIFEST_BYTES:
                            continue
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                            content = f.read(_MAX_MANIFEST_BYTES)
                            if indicator["pattern"] in content:
                                detected.add(fw)
                    except OSError:
                        continue

        return sorted(detected)

    async def detect_database_frameworks(self, workspace_path: str) -> List[str]:
        return await asyncio.to_thread(self._detect_sync, workspace_path)
