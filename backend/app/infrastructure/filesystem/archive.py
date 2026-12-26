import stat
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
        with zipfile.ZipFile(archive_path) as zf:
            members = zf.infolist()
            if len(members) > MAX_FILES:
                raise ArchiveSecurityError(f'Too many files: {len(members)} > {MAX_FILES}')
            total_size = sum(m.file_size for m in members)
            if total_size > MAX_TOTAL_SIZE:
                raise ArchiveSecurityError(f'Archive too large when extracted: {total_size}')
            compressed = sum(m.compress_size for m in members)
            if compressed > 0 and total_size / compressed > MAX_COMPRESSION_RATIO:
                raise ArchiveSecurityError('Suspicious compression ratio (possible zip bomb)')
            for member in members:
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ArchiveSecurityError(f'Symlinks are not allowed in archives: {member.filename}')
                self._validate_member_path(member.filename, dest)
                if member.file_size > MAX_FILE_SIZE:
                    raise ArchiveSecurityError(f'File too large: {member.filename}')
                zf.extract(member, dest)

    def _validate_member_path(self, member_path: str, dest: Path) -> None:
        validate_archive_member(member_path, str(dest.resolve()))

extractor = SecureArchiveExtractor()
