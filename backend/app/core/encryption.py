"""Encryption-at-rest helpers using Fernet (AES-128-CBC + HMAC-SHA256)."""
from functools import lru_cache
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


@lru_cache
def _get_fernet() -> Fernet:
    return Fernet(get_settings().resolve_fernet_key())


def reset_fernet_cache() -> None:
    _get_fernet.cache_clear()


def encrypt_bytes(data: bytes) -> bytes:
    return _get_fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    try:
        return _get_fernet().decrypt(token)
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored payload — encryption key mismatch or corrupt data.") from exc


def encrypt_text(value: str | None) -> str | None:
    if value is None:
        return None
    return _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_text(token: str | None) -> str | None:
    if token is None:
        return None
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored field.") from exc


def encrypt_json(payload: Any) -> str:
    raw = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
    return _get_fernet().encrypt(raw).decode("utf-8")


def decrypt_json(token: str) -> Any:
    raw = decrypt_bytes(token.encode("utf-8"))
    return json.loads(raw.decode("utf-8"))


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
