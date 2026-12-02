"""Field-level encryption for sensitive free text (chat messages, notes, titles).

Values are stored as ``enc1:<fernet token>``. Without FIELD_ENCRYPTION_KEY (development only) values
are stored as plain text; the application refuses to start in production without a key.
Rows written before a key was configured stay readable because they carry no prefix.
"""

from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.config import get_settings

PREFIX = "enc1:"


@lru_cache
def _fernet(key: str | None) -> Fernet | None:
    return Fernet(key.encode()) if key else None


class EncryptedText(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        if value is None:
            return None
        fernet = _fernet(get_settings().field_encryption_key)
        if fernet is None:
            return value
        return PREFIX + fernet.encrypt(value.encode()).decode()

    def process_result_value(self, value: str | None, dialect) -> str | None:
        if value is None or not value.startswith(PREFIX):
            return value
        fernet = _fernet(get_settings().field_encryption_key)
        if fernet is None:
            raise RuntimeError("FIELD_ENCRYPTION_KEY is required to read encrypted data.")
        try:
            return fernet.decrypt(value[len(PREFIX) :].encode()).decode()
        except InvalidToken as exc:
            raise RuntimeError("Stored data could not be decrypted with FIELD_ENCRYPTION_KEY.") from exc
