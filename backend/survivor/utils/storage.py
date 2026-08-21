import os
import uuid
from .security import encrypt_bytes, decrypt_bytes

# Local folder acting as our "S3 bucket"
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "secure_storage")
os.makedirs(STORAGE_DIR, exist_ok=True)


def upload_encrypted_file(file_bytes: bytes, extension: str = "jpg") -> str:
    """
    Encrypts and saves a file locally (mock S3 upload).
    Returns a fake 'URL' (actually a local file path) to store in the DB.
    """
    encrypted_data = encrypt_bytes(file_bytes)

    filename = f"{uuid.uuid4()}.{extension}.enc"
    filepath = os.path.join(STORAGE_DIR, filename)

    with open(filepath, "wb") as f:
        f.write(encrypted_data)

    # In a real S3 setup this would be an https:// URL.
    # Here, we just store the local path as the "url".
    return filepath


def download_decrypted_file(filepath: str) -> bytes:
    """Reads and decrypts a file saved by upload_encrypted_file()."""
    with open(filepath, "rb") as f:
        encrypted_data = f.read()
    return decrypt_bytes(encrypted_data)


def delete_file(filepath: str):
    """Permanently deletes a stored file (used in the 'Burn Notice')."""
    if os.path.exists(filepath):
        os.remove(filepath)