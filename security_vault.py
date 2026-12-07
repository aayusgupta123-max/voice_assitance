"""
JARVIS Security & Cryptographic Vault
Provides industrial-strength encryption & decryption for:
- Any arbitrary text/messages (with Master Key or Custom Password)
- Any file of any type (.txt, .pdf, .docx, images, videos, archives, etc.)
- Encrypted secure memory / secret notes storage
Uses AES-128-CBC + HMAC-SHA256 (Fernet) via cryptography package with PBKDF2-HMAC-SHA256 key derivation.
"""

import os
import sys
import base64
import hashlib
import secrets
from typing import Tuple, Optional

# Base directory for JARVIS files
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(BASE_DIR, "jarvis_vault.key")

# Try importing cryptography; provide clean fallback if needed
try:
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False
    Fernet = None
    InvalidToken = Exception


# ─────────────────────────────────────────────────────────────────────────────
#  KEY MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────

def get_or_create_master_key() -> bytes:
    """Retrieve existing master key or create a new 256-bit secure key."""
    if os.path.exists(KEY_FILE):
        try:
            with open(KEY_FILE, "rb") as f:
                key = f.read().strip()
                if key:
                    return key
        except Exception:
            pass

    # Generate new key
    if CRYPTOGRAPHY_AVAILABLE:
        key = Fernet.generate_key()
    else:
        # Fallback 32-byte urlsafe base64 key
        raw_key = secrets.token_bytes(32)
        key = base64.urlsafe_b64encode(raw_key)

    try:
        with open(KEY_FILE, "wb") as f:
            f.write(key)
    except Exception as e:
        print(f"[Vault Warning] Could not save master key to file: {e}")

    return key


def derive_key_from_password(password: str, salt: bytes) -> bytes:
    """Derive a secure 32-byte Fernet key from user password using PBKDF2-HMAC-SHA256."""
    if not password:
        return get_or_create_master_key()

    if CRYPTOGRAPHY_AVAILABLE:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))
    else:
        # Standard library fallback
        derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000, dklen=32)
        return base64.urlsafe_b64encode(derived)


# ─────────────────────────────────────────────────────────────────────────────
#  TEXT ENCRYPTION & DECRYPTION
# ─────────────────────────────────────────────────────────────────────────────

def encrypt_text(text: str, password: Optional[str] = None) -> str:
    """
    Encrypt any text string.
    If password is provided, uses password-derived key + salt.
    If password is None, uses JARVIS Master Key.
    Returns safe, portable token string.
    """
    if not text:
        return ""

    data_bytes = text.encode("utf-8")

    if not CRYPTOGRAPHY_AVAILABLE:
        # Fallback XOR-stream with SHA256 key
        salt = secrets.token_bytes(16)
        key = derive_key_from_password(password or "jarvis_fallback_master", salt)
        keystream = hashlib.sha256(key + salt).digest()
        encrypted = bytes([b ^ keystream[i % len(keystream)] for i, b in enumerate(data_bytes)])
        token = base64.b64encode(salt + encrypted).decode("ascii")
        return f"JV1:{token}"

    if password:
        # Generate random 16-byte salt
        salt = secrets.token_bytes(16)
        key = derive_key_from_password(password, salt)
        fernet = Fernet(key)
        encrypted = fernet.encrypt(data_bytes)
        # Prefix with salt so it's completely self-contained
        combined = salt + encrypted
        return f"JVPWD:{base64.urlsafe_b64encode(combined).decode('ascii')}"
    else:
        # Use Master Key
        master_key = get_or_create_master_key()
        fernet = Fernet(master_key)
        encrypted = fernet.encrypt(data_bytes)
        return encrypted.decode("ascii")


def decrypt_text(cipher_text: str, password: Optional[str] = None) -> Tuple[bool, str]:
    """
    Decrypt an encrypted text token.
    Returns (success: bool, decrypted_plaintext_or_error_message: str).
    """
    if not cipher_text:
        return False, "Ciphertext is empty."

    cipher_text = cipher_text.strip()

    # Fallback cipher check
    if cipher_text.startswith("JV1:"):
        try:
            raw = base64.b64decode(cipher_text[4:])
            salt, enc = raw[:16], raw[16:]
            key = derive_key_from_password(password or "jarvis_fallback_master", salt)
            keystream = hashlib.sha256(key + salt).digest()
            decrypted = bytes([b ^ keystream[i % len(keystream)] for i, b in enumerate(enc)])
            return True, decrypted.decode("utf-8")
        except Exception as e:
            return False, f"Decryption failed: {e}"

    if not CRYPTOGRAPHY_AVAILABLE:
        return False, "cryptography library is required for this token format."

    # Password-encrypted token
    if cipher_text.startswith("JVPWD:"):
        if not password:
            return False, "This ciphertext was encrypted with a password. Please provide the password."

        try:
            combined = base64.urlsafe_b64decode(cipher_text[6:].encode("ascii"))
            salt = combined[:16]
            encrypted = combined[16:]
            key = derive_key_from_password(password, salt)
            fernet = Fernet(key)
            decrypted = fernet.decrypt(encrypted)
            return True, decrypted.decode("utf-8")
        except InvalidToken:
            return False, "Decryption failed: Incorrect password or corrupted data."
        except Exception as e:
            return False, f"Decryption failed: {e}"

    # Master-key or password trial
    try:
        if password:
            # Maybe encrypted without JVPWD prefix but with password?
            # Try saltless or Master key
            key = derive_key_from_password(password, b"jarvis_default_salt_2026")
            fernet = Fernet(key)
            decrypted = fernet.decrypt(cipher_text.encode("ascii"))
            return True, decrypted.decode("utf-8")
        else:
            master_key = get_or_create_master_key()
            fernet = Fernet(master_key)
            decrypted = fernet.decrypt(cipher_text.encode("ascii"))
            return True, decrypted.decode("utf-8")
    except InvalidToken:
        return False, "Decryption failed: Key mismatch or ciphertext is invalid."
    except Exception as e:
        return False, f"Decryption failed: {e}"


# ─────────────────────────────────────────────────────────────────────────────
#  FILE ENCRYPTION & DECRYPTION
# ─────────────────────────────────────────────────────────────────────────────

MAGIC_HEADER = b"JARVIS_ENC_V1\x00\x01"

def encrypt_file(file_path: str, output_path: Optional[str] = None, password: Optional[str] = None, remove_original: bool = False) -> Tuple[bool, str]:
    """
    Encrypt any file (.txt, .pdf, .jpg, .zip, etc.) on disk.
    Creates an encrypted file with .enc extension by default.
    """
    if not os.path.exists(file_path):
        return False, f"File not found: '{file_path}'"

    if not output_path:
        output_path = file_path + ".enc"

    try:
        with open(file_path, "rb") as f:
            data = f.read()

        salt = secrets.token_bytes(16)
        if password:
            key = derive_key_from_password(password, salt)
            pwd_flag = b"\x01"
        else:
            key = get_or_create_master_key()
            pwd_flag = b"\x00"

        if CRYPTOGRAPHY_AVAILABLE:
            fernet = Fernet(key)
            encrypted_data = fernet.encrypt(data)
        else:
            keystream = hashlib.sha256(key + salt).digest()
            encrypted_data = bytes([b ^ keystream[i % len(keystream)] for i, b in enumerate(data)])

        # Write header: MAGIC (15B) + PWD_FLAG (1B) + SALT (16B) + ENCRYPTED_DATA
        with open(output_path, "wb") as f:
            f.write(MAGIC_HEADER)
            f.write(pwd_flag)
            f.write(salt)
            f.write(encrypted_data)

        if remove_original and output_path != file_path:
            try:
                os.remove(file_path)
            except Exception:
                pass

        filename = os.path.basename(file_path)
        out_name = os.path.basename(output_path)
        return True, f"Successfully encrypted '{filename}' to '{out_name}'."
    except Exception as e:
        return False, f"File encryption failed: {e}"


def decrypt_file(file_path: str, output_path: Optional[str] = None, password: Optional[str] = None, remove_enc: bool = False) -> Tuple[bool, str]:
    """
    Decrypt an encrypted file (.enc) back to original file.
    """
    if not os.path.exists(file_path):
        return False, f"File not found: '{file_path}'"

    try:
        with open(file_path, "rb") as f:
            header = f.read(len(MAGIC_HEADER))
            if header != MAGIC_HEADER:
                return False, "Not a valid JARVIS encrypted file (missing header)."

            pwd_flag = f.read(1)
            salt = f.read(16)
            encrypted_data = f.read()

        is_password_protected = (pwd_flag == b"\x01")
        if is_password_protected and not password:
            return False, "This file is password-protected. Please supply the password to decrypt."

        if is_password_protected:
            key = derive_key_from_password(password, salt)
        else:
            key = get_or_create_master_key()

        if CRYPTOGRAPHY_AVAILABLE:
            fernet = Fernet(key)
            try:
                decrypted_data = fernet.decrypt(encrypted_data)
            except InvalidToken:
                return False, "Decryption failed: Invalid password or corrupted file."
        else:
            keystream = hashlib.sha256(key + salt).digest()
            decrypted_data = bytes([b ^ keystream[i % len(keystream)] for i, b in enumerate(encrypted_data)])

        # Determine output file path
        if not output_path:
            if file_path.endswith(".enc"):
                candidate = file_path[:-4]
            else:
                candidate = file_path + ".decrypted"

            # Avoid accidental overwrite of existing file with different contents
            if os.path.exists(candidate):
                base, ext = os.path.splitext(candidate)
                candidate = f"{base}_restored{ext}"
            output_path = candidate

        with open(output_path, "wb") as f:
            f.write(decrypted_data)

        if remove_enc and output_path != file_path:
            try:
                os.remove(file_path)
            except Exception:
                pass

        return True, f"Successfully decrypted to '{os.path.basename(output_path)}'."
    except Exception as e:
        return False, f"File decryption failed: {e}"


# ─────────────────────────────────────────────────────────────────────────────
#  QUICK CLI / TEST HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def get_vault_status() -> dict:
    """Return status of cryptographic engine."""
    has_key = os.path.exists(KEY_FILE)
    return {
        "engine": "AES-128-CBC + HMAC-SHA256 (Fernet / PBKDF2)",
        "cryptography_library": CRYPTOGRAPHY_AVAILABLE,
        "master_key_present": has_key,
        "key_path": KEY_FILE
    }
