from pathlib import Path
import tempfile
import shutil
import os
from app.core.config import settings

class Workspace:
    def __init__(self, workspace_root: str | None = None):
        root_dir = workspace_root or settings.workers.workspace_root
        self._root = Path(root_dir)
        self._root.mkdir(parents=True, exist_ok=True)
        self._path: Path | None = None
    
    async def __aenter__(self) -> Path:
        self._path = Path(tempfile.mkdtemp(dir=self._root))
        return self._path
    
    async def __aexit__(self, *_: object) -> None:
        if self._path and self._path.exists():
            shutil.rmtree(self._path, ignore_errors=True)

def create_workspace() -> Workspace:
    return Workspace()
