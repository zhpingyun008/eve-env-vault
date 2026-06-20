"""Server-side crypto utilities for API key generation. Encryption is client-side."""
import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def generate_key() -> str:
    """Generate a base64-encoded AES-256 key for client-side use."""
    key = AESGCM.generate_key(bit_length=256)
    return base64.b64encode(key).decode()


def decrypt_vars(encrypted_data: str, nonce: str, tag: str, key_b64: str) -> bytes:
    """Decrypt client-encrypted data (used only for server-side verification)."""
    key = base64.b64decode(key_b64)
    nonce_bytes = base64.b64decode(nonce)
    tag_bytes = base64.b64decode(tag)
    data_bytes = base64.b64decode(encrypted_data)

    aesgcm = AESGCM(key)
    # GCM: ciphertext + tag combined
    return aesgcm.decrypt(nonce_bytes, data_bytes + tag_bytes, None)


def encrypt_vars(plaintext: bytes, key_b64: str) -> tuple[str, str, str]:
    """Encrypt data client-side style (for testing)."""
    key = base64.b64decode(key_b64)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext, None)
    # ct already includes tag at the end (GCM mode)
    encrypted_data = base64.b64encode(ct[:-16]).decode()
    tag = base64.b64encode(ct[-16:]).decode()
    nonce_b64 = base64.b64encode(nonce).decode()
    return encrypted_data, nonce_b64, tag
