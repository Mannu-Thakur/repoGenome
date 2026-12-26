import re
import subprocess
import tempfile
import shutil
import os
from pathlib import Path
from app.core.config import settings
from app.core.security import validate_repository_url
from app.core.exceptions import AnalysisError

_SAFE_REF_RE = re.compile(r"^[a-zA-Z0-9._/\-]{1,255}$")
_SAFE_SINCE_RE = re.compile(r"^[a-zA-Z0-9._:\-+]{1,64}$")

class CloneManager:
    def __init__(self, workspace_root: str | None = None):
        self.workspace_root = workspace_root or settings.workers.workspace_root
        if not self.workspace_root or self.workspace_root.startswith('/tmp'):
            self.workspace_root = os.path.join(tempfile.gettempdir(), 'repogenome-workspaces')
        os.makedirs(self.workspace_root, exist_ok=True)
    
    async def shallow_clone(self, url: str, branch: str = 'HEAD', depth: int | None = None) -> Path:
        """Clone a repository shallowly. Returns workspace path."""
        import asyncio
        validate_repository_url(url)  # SSRF check before ANY network call
        clean_branch = (branch or '').strip()
        if clean_branch and clean_branch.upper() != 'HEAD':
            if clean_branch.startswith('-') or '..' in clean_branch or not _SAFE_REF_RE.match(clean_branch):
                raise AnalysisError(f'Invalid branch name: {branch!r}')
        depth = depth or settings.workers.shallow_clone_depth
        workspace = Path(tempfile.mkdtemp(dir=self.workspace_root))
        try:
            branch_args = ['--branch', clean_branch] if clean_branch and clean_branch.upper() != 'HEAD' else []
            cmd = [
                'git', 'clone',
                '--depth', str(int(depth)),
                '--single-branch',
                *branch_args,
                '--no-tags',
                '--',
                url,
                str(workspace / 'repo'),
            ]
            
            def _run_cmd():
                return subprocess.run(
                    cmd, capture_output=True, text=True, timeout=300,
                    env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'},  # prevent interactive prompts
                )

            result = await asyncio.to_thread(_run_cmd)
            if result.returncode != 0:
                shutil.rmtree(workspace, ignore_errors=True)
                raise AnalysisError(f'Git clone failed: {result.stderr[:500]}')
            return workspace / 'repo'
        except Exception:
            shutil.rmtree(workspace, ignore_errors=True)
            raise
    
    async def fetch_incremental(self, workspace: Path, since_sha: str) -> None:
        """Deepen clone to include commits since_sha."""
        import asyncio
        clean_since = (since_sha or '').strip()
        if not clean_since or clean_since.startswith('-') or not _SAFE_SINCE_RE.match(clean_since):
            raise AnalysisError(f'Invalid since_sha value: {since_sha!r}')
        def _run_fetch():
            return subprocess.run(
                ['git', 'fetch', '--shallow-since', clean_since],
                cwd=str(workspace), capture_output=True, text=True, timeout=120,
                env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'},
            )
        result = await asyncio.to_thread(_run_fetch)
        if result.returncode != 0:
            raise AnalysisError(f'Git fetch failed: {result.stderr[:500]}')
    
    def cleanup(self, workspace: Path) -> None:
        shutil.rmtree(workspace.parent, ignore_errors=True)

clone_manager = CloneManager()
