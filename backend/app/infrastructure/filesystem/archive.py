import stat
import unicodedata
import zipfile
from pathlib import Path
from app.core.exceptions import ArchiveSecurityError
from app.core.security import validate_archive_member

MAX_FILES = 100_000
MAX_TOTAL_SIZE = 5 * 1024 ** 3  # 5GB
MAX_COMPRESSION_RATIO = 100
MAX_FILE_SIZE = 100 * 1024 ** 2  # 100MB

class SecureArchiveExtractor:
    def extract_zip(self, archive_path: Path, dest: Path) -> None:
        dest.mkdir(parents=True, exist_ok=True)
        dest_resolved = dest.resolve()
        total_written = 0
        with zipfile.ZipFile(archive_path) as zf:
            members = zf.infolist()
            if len(members) > MAX_FILES:
                raise ArchiveSecurityError(f'Too many files: {len(members)} > {MAX_FILES}')
            declared_total = sum(m.file_size for m in members)
            if declared_total > MAX_TOTAL_SIZE:
                raise ArchiveSecurityError(f'Archive too large when extracted: {declared_total}')
            compressed = sum(m.compress_size for m in members)
            if compressed > 0 and declared_total / compressed > MAX_COMPRESSION_RATIO:
                raise ArchiveSecurityError('Suspicious compression ratio (possible zip bomb)')
            # Reject collisions before opening any file, even on case-sensitive systems.
            names: set[str] = set()
            for member in members:
                self._validate_member_path(member.filename, dest_resolved)
                name = member.filename.replace("\\", "/").removesuffix("/")
                key = unicodedata.normalize("NFC", name).casefold()
                target = dest_resolved / name
                if key in names or target.is_symlink() or (target.exists() and not member.is_dir()):
                    raise ArchiveSecurityError("Conflicting archive member path")
                names.add(key)
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ArchiveSecurityError(f'Symlinks are not allowed in archives: {member.filename}')
                if member.file_size > MAX_FILE_SIZE:
                    raise ArchiveSecurityError(f'File too large: {member.filename}')
            for member in members:
                name = member.filename.replace("\\", "/")
                if member.is_dir():
                    (dest_resolved / name).mkdir(parents=True, exist_ok=True)
                    continue
                target_path = (dest_resolved / name).resolve()
                if not target_path.is_relative_to(dest_resolved):
                    raise ArchiveSecurityError(f'Resolved path escapes extraction root: {member.filename}')
                target_path.parent.mkdir(parents=True, exist_ok=True)
                member_written = 0
                compressed_bytes = max(1, member.compress_size)
                with zf.open(member, 'r') as src, target_path.open('xb') as out:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        member_written += len(chunk)
                        total_written += len(chunk)
                        if member_written > MAX_FILE_SIZE:
                            raise ArchiveSecurityError(f'File exceeded maximum extracted size: {member.filename}')
                        if total_written > MAX_TOTAL_SIZE:
                            raise ArchiveSecurityError('Archive exceeded maximum total extracted size')
                        # Guard against spoofed header file_size zip bombs using actual written bytes
                        if member_written > 10 * 1024 * 1024 and (member_written / compressed_bytes) > MAX_COMPRESSION_RATIO:
                            raise ArchiveSecurityError(
                                f'Actual compression ratio exceeded limit (possible zip bomb): {member.filename}'
                            )
                        out.write(chunk)

    def _validate_member_path(self, member_path: str, dest: Path) -> None:
        validate_archive_member(member_path, str(dest.resolve()))

extractor = SecureArchiveExtractor()
