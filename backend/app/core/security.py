import os
import socket
import ipaddress
import secrets
import hashlib
from urllib.parse import urlparse
from datetime import datetime, timedelta, timezone
from typing import Literal
from jose import jwt, JWTError
try:
    import bcrypt
except ImportError:
    _bcrypt = None
else:
    _bcrypt = bcrypt
try:
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
except ImportError:
    pwd_context = None

from pydantic import BaseModel
from app.core.config import settings
from app.core.exceptions import AuthenticationError, SSRFProtectionError, ArchiveSecurityError

class TokenPayload(BaseModel):
    sub: str
    exp: datetime
    type: Literal['access', 'refresh']
    jti: str

def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.security.access_token_expire_minutes)
    
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "type": "access",
        "jti": secrets.token_urlsafe(16)
    }
    encoded_jwt: str = jwt.encode(to_encode, settings.security.jwt_secret_key, algorithm=settings.security.jwt_algorithm)
    return encoded_jwt

def create_refresh_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.security.refresh_token_expire_days)
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "type": "refresh",
        "jti": secrets.token_urlsafe(16)
    }
    encoded_jwt: str = jwt.encode(to_encode, settings.security.jwt_secret_key, algorithm=settings.security.jwt_algorithm)
    return encoded_jwt

def verify_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.security.jwt_secret_key, algorithms=[settings.security.jwt_algorithm])
        token_data = TokenPayload(**payload)
        
        if token_data.exp < datetime.now(timezone.utc):
            raise AuthenticationError("Token expired")
            
        return token_data
    except JWTError:
        raise AuthenticationError("Invalid token")
    except ValueError:
        raise AuthenticationError("Invalid token payload structure")

def hash_password(plain: str) -> str:
    plain_bytes = plain.encode("utf-8")
    if _bcrypt is not None and len(plain_bytes) <= 72:
        digest: bytes = _bcrypt.hashpw(plain_bytes, _bcrypt.gensalt())
        return digest.decode("utf-8")
    if pwd_context is not None and len(plain_bytes) <= 72:
        try:
            hashed: str = pwd_context.hash(plain)
            return hashed
        except Exception:
            pass
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", plain_bytes, salt, 100000)
    return f"pbkdf2_sha256${salt.hex()}${key.hex()}"

def verify_password(plain: str, hashed: str) -> bool:
    parts = hashed.split("$")
    if len(parts) == 3 and parts[0] == "pbkdf2_sha256":
        try:
            salt = bytes.fromhex(parts[1])
            expected_key = bytes.fromhex(parts[2])
        except ValueError:
            return False
        if len(salt) != 16 or len(expected_key) != 32:
            return False
        key = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, 100000)
        return secrets.compare_digest(key, expected_key)
    plain_bytes = plain.encode("utf-8")
    if len(plain_bytes) > 72 and hashed.startswith(("$2a$", "$2b$", "$2y$")):
        return False
    if _bcrypt is not None and hashed.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bool(_bcrypt.checkpw(plain_bytes, hashed.encode("utf-8")))
        except Exception:
            return False
    if pwd_context is not None:
        try:
            return bool(pwd_context.verify(plain, hashed))
        except Exception:
            return False
    return False

def generate_api_key() -> tuple[str, str]:
    raw_key = f"rg_{secrets.token_urlsafe(32)}"
    hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()
    return raw_key, hashed_key

_ALWAYS_BLOCKED_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)


def _check_ip_allowed(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, blocked_networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> None:
    candidates = [ip]
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        candidates.append(ip.ipv4_mapped)
    for candidate in candidates:
        if not candidate.is_global or candidate.is_loopback or candidate.is_link_local or candidate.is_multicast or candidate.is_unspecified:
            raise SSRFProtectionError(f"IP {ip} is in a blocked range")
        for blocked in blocked_networks:
            if candidate in blocked:
                raise SSRFProtectionError(f"IP {ip} is in blocked range {blocked}")


def validate_repository_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.username is not None or parsed.query or parsed.fragment or parsed.port not in (443, None):
        raise SSRFProtectionError(f"Blocked scheme: {parsed.scheme}")
    hostname = parsed.hostname
    if not hostname:
        raise SSRFProtectionError("Invalid hostname")

    try:
        addr_info = socket.getaddrinfo(hostname, 443)
    except socket.gaierror:
        raise SSRFProtectionError("Cannot resolve hostname")

    blocked_networks = [
        *[ipaddress.ip_network(r) for r in settings.security.ssrf_blocked_ranges],
        *_ALWAYS_BLOCKED_NETWORKS,
    ]

    if not addr_info:
        raise SSRFProtectionError("Cannot resolve hostname")
    for info in addr_info:
        raw_ip = info[4][0].split("%", 1)[0]
        ip = ipaddress.ip_address(raw_ip)
        _check_ip_allowed(ip, blocked_networks)
    return url


def validate_archive_member(member_path: str, extraction_root: str) -> None:
    if "\x00" in member_path:
        raise ArchiveSecurityError("Null byte detected in archive member path")
    normalized = member_path.replace("\\", "/")
    if (
        ".." in normalized.split("/")
        or normalized.startswith("/")
        or os.path.isabs(member_path)
        or (len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha())
    ):
        raise ArchiveSecurityError("Invalid path traversal detected")

    parts = normalized.removesuffix("/").split("/")
    reserved = {"aux", "con", "nul", "prn"} | {
        f"{device}{i}" for device in ("com", "lpt") for i in range(1, 10)
    }
    if len(parts) > 64 or len(normalized.encode("utf8")) > 1024:
        raise ArchiveSecurityError("Archive path exceeds supported depth or length")
    for part in parts:
        if (
            not part or part.endswith((" ", ".")) or ":" in part
            or part.casefold() == ".git" or part.split(".")[0].casefold() in reserved
            or any(ord(char) < 32 for char in part)
        ):
            raise ArchiveSecurityError("Archive member has an unsupported path")

    target_path = os.path.abspath(os.path.join(extraction_root, member_path))
    base_path = os.path.abspath(extraction_root)
    # Use commonpath to guard against sibling-prefix attacks like /tmp/target_evil
    # bypassing a simple startswith('/tmp/target') check
    try:
        if os.path.commonpath([target_path, base_path]) != base_path:
            raise ArchiveSecurityError("Path extracts outside target directory")
    except ValueError:
        # commonpath raises ValueError on Windows when paths are on different drives
        raise ArchiveSecurityError("Path extracts outside target directory")

