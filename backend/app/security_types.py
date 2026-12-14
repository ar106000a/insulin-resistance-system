"""AES-256-GCM encrypted column type: PII is ciphertext at rest (SDD §9, §11)."""
import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from .config import settings


def encrypt_text(plaintext: str) -> str:
    nonce = os.urandom(12)
    ct = AESGCM(settings.aes_key_bytes).encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt_text(token: str) -> str:
    raw = base64.b64decode(token)
    return AESGCM(settings.aes_key_bytes).decrypt(raw[:12], raw[12:], None).decode()


class EncryptedString(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_text(str(value))

    def process_result_value(self, value, dialect):
        return None if value is None else decrypt_text(value)
