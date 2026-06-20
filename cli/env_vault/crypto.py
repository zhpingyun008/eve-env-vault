"""Client-side AES-256-GCM encryption for Env Vault CLI."""
import os
import json
import base64
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def generate_key() -> str:
    """Generate a new base64-encoded AES-256 key."""
    key = AESGCM.generate_key(bit_length=256)
    return base64.b64encode(key).decode()


def load_key(key_path: Path) -> str:
    """Load encryption key from file or generate one."""
    if key_path.exists():
        return key_path.read_text().strip()
    key = generate_key()
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(key)
    print(f"  🔑 Generated new encryption key: {key_path}")
    return key


def encrypt_vars(vars_dict: dict, key_b64: str) -> tuple[str, str, str]:
    """Encrypt a dict of env vars. Returns (encrypted_data_b64, nonce_b64, tag_b64)."""
    key = base64.b64decode(key_b64)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    plaintext = json.dumps(vars_dict, sort_keys=True).encode("utf-8")
    ciphertext = aesgcm.encrypt(nonce, plaintext, None)
    # ciphertext includes the 16-byte GCM tag at the end
    encrypted_data = base64.b64encode(ciphertext[:-16]).decode()
    tag = base64.b64encode(ciphertext[-16:]).decode()
    nonce_b64 = base64.b64encode(nonce).decode()
    return encrypted_data, nonce_b64, tag


def decrypt_vars(encrypted_data_b64: str, nonce_b64: str, tag_b64: str, key_b64: str) -> dict:
    """Decrypt encrypted env vars back into a dict."""
    key = base64.b64decode(key_b64)
    aesgcm = AESGCM(key)
    nonce = base64.b64decode(nonce_b64)
    ct = base64.b64decode(encrypted_data_b64) + base64.b64decode(tag_b64)
    plaintext = aesgcm.decrypt(nonce, ct, None)
    return json.loads(plaintext.decode("utf-8"))


def parse_dotenv(path: Path) -> dict:
    """Parse a .env file into a dict."""
    vars_dict = {}
    if not path.exists():
        return vars_dict
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            vars_dict[key.strip()] = value.strip()
    return vars_dict


def write_dotenv(path: Path, vars_dict: dict):
    """Write a dict to a .env file."""
    lines = [f"{k}={v}" for k, v in vars_dict.items()]
    path.write_text("\n".join(lines) + "\n")
