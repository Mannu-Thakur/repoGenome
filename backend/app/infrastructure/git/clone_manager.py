import asyncio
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

def _git_env() -> dict[str, str]:
    """Use only OS essentials. Do not inherit credentials or user Git overrides."""
    env = {
        key: value for key, value in os.environ.items()
        if key.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "WINDIR", "LANG"}
    }
    return {
        **env,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "https",
        "GIT_LFS_SKIP_SMUDGE": "1",
    }


class CloneManager:
    def __init__(self, workspace_root: str | None = None):
        self.workspace_root = workspace_root or settings.workers.workspace_root
        if not self.workspace_root or self.workspace_root.startswith('/tmp'):
            self.workspace_root = os.path.join(tempfile.gettempdir(), 'repogenome-workspaces')
        os.makedirs(self.workspace_root, exist_ok=True)
    
    async def shallow_clone(self, url: str, branch: str = 'HEAD', depth: int | None = None) -> Path:
        """Clone a repository shallowly. Returns workspace path."""
        await asyncio.to_thread(validate_repository_url, url)
        clean_branch = (branch or '').strip()
        if clean_branch and clean_branch.upper() != 'HEAD':
            if clean_branch.startswith('-') or '..' in clean_branch or not _SAFE_REF_RE.match(clean_branch):
                raise AnalysisError(f'Invalid branch name: {branch!r}')
        depth = depth or settings.workers.shallow_clone_depth
        workspace = Path(tempfile.mkdtemp(dir=self.workspace_root))
        try:
            branch_args = ['--branch', clean_branch] if clean_branch and clean_branch.upper() != 'HEAD' else []
            cmd = [
                'git', '-c', 'http.followRedirects=false', 'clone', '--no-recurse-submodules',
                '--depth', str(int(depth)),
                '--single-branch',
                *branch_args,
                '--no-tags',
                '--',
                url,
                str(workspace / 'repo'),
            ]
            
            def _run_cmd() -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    cmd, capture_output=True, text=True, timeout=300,
                    env=_git_env(),  # prevent interactive prompts
                )

            result = await asyncio.to_thread(_run_cmd)
            if result.returncode != 0:
                shutil.rmtree(workspace, ignore_errors=True)
                raise AnalysisError('Git clone failed. Check repository access and branch.')
            return workspace / 'repo'
        except (Exception, asyncio.CancelledError):
            shutil.rmtree(workspace, ignore_errors=True)
            raise

    async def head_sha(self, workspace: Path) -> str:
        result = await asyncio.to_thread(
            subprocess.run, ["git", "rev-parse", "--verify", "HEAD"],
            cwd=workspace, capture_output=True, text=True, timeout=15, env=_git_env(),
        )
        sha = result.stdout.strip().lower()
        if result.returncode or not re.fullmatch("[0-9a-f]{40}", sha):
            raise AnalysisError("Cannot identify checked-out commit")
        return sha
    
    async def fetch_incremental(self, workspace: Path, since_sha: str) -> None:
        """Deepen clone to include commits since_sha."""
        import asyncio
        clean_since = (since_sha or '').strip()
        if not clean_since or clean_since.startswith('-') or not _SAFE_SINCE_RE.match(clean_since):
            raise AnalysisError(f'Invalid since_sha value: {since_sha!r}')
        def _run_fetch() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ['git', '-c', 'http.followRedirects=false', 'fetch', '--no-recurse-submodules', '--shallow-since', clean_since],
                cwd=str(workspace), capture_output=True, text=True, timeout=120,
                env=_git_env(),
            )
        result = await asyncio.to_thread(_run_fetch)
        if result.returncode != 0:
            raise AnalysisError('Git history fetch failed')
    
    def cleanup(self, workspace: Path) -> None:
        if workspace.name != "repo" or workspace.parent.parent.resolve() != Path(self.workspace_root).resolve():
            raise AnalysisError("Refusing cleanup outside managed workspace")
        shutil.rmtree(workspace.parent, ignore_errors=True)

clone_manager = CloneManager()
