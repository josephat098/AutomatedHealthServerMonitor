import base64
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Any, Optional, Union
import uuid
import bcrypt
from cryptography.fernet import Fernet, InvalidToken
import jwt

from app.core.config import settings

MAX_BCRYPT_PASSWORD_BYTES = 72


def _get_fernet() -> Fernet:
    """
    Returns a Fernet symmetric cipher instance using CREDENTIAL_ENCRYPTION_KEY
    if configured, or a deterministic 32-byte key derived from SECRET_KEY.
    """
    if settings.CREDENTIAL_ENCRYPTION_KEY:
        key_bytes = settings.CREDENTIAL_ENCRYPTION_KEY.encode("utf-8")
    else:
        digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
        key_bytes = base64.urlsafe_b64encode(digest)
    return Fernet(key_bytes)


def encrypt_secret(plaintext: Optional[str]) -> Optional[str]:
    """Encrypts a sensitive credential (SSH private key, password, passphrase) at rest."""
    if not plaintext:
        return None
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypts an encrypted credential stored at rest."""
    if not ciphertext:
        return None
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored server credentials") from exc


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain text password against a bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > MAX_BCRYPT_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
    except ValueError:
        return False


def get_password_hash(password: str) -> str:
    """Hashes a password with a generated bcrypt salt."""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError(f"Password must not exceed {MAX_BCRYPT_PASSWORD_BYTES} bytes")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def _build_jwt_token(
    subject: Union[str, Any],
    token_type: str,
    expires_delta: timedelta,
    extra_claims: Optional[dict] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + expires_delta
    to_encode = {
        "sub": str(subject),
        "token_type": token_type,
        "jti": str(uuid.uuid4()),
        "exp": expire,
        "iat": now,
        "nbf": now,
    }
    if extra_claims:
        to_encode.update(extra_claims)
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_access_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[dict] = None,
) -> str:
    """Creates a signed JWT Access Token with expiration, jti, and custom claims."""
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return _build_jwt_token(
        subject=subject,
        token_type="access",
        expires_delta=delta,
        extra_claims=extra_claims,
    )


def create_refresh_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[dict] = None,
) -> str:
    """Creates a signed JWT Refresh Token for renewing expired access tokens."""
    delta = expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return _build_jwt_token(
        subject=subject,
        token_type="refresh",
        expires_delta=delta,
        extra_claims=extra_claims,
    )


def decode_token(token: str, expected_type: Optional[str] = None) -> dict:
    """
    Decodes and validates a JWT token signature, expiration, and optional token_type.
    """
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    if expected_type is not None and payload.get("token_type") != expected_type:
        raise jwt.InvalidTokenError(f"Invalid token type; expected '{expected_type}'")
    return payload


def decode_access_token(token: str) -> dict:
    """Decodes and validates a JWT access token."""
    return decode_token(token, expected_type="access")


def decode_refresh_token(token: str) -> dict:
    """Decodes and validates a JWT refresh token."""
    return decode_token(token, expected_type="refresh")
