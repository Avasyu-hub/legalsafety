import os
import jwt
import uuid
import datetime
from cryptography.fernet import Fernet
from PIL import Image
import io
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET environment variable is required but not set. Set it in .env file.")

JWT_ALGORITHM = "HS256"

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise RuntimeError("ENCRYPTION_KEY environment variable is required but not set. Set it in .env file.")

fernet = Fernet(ENCRYPTION_KEY.encode())


def create_timeline_token():
    """Creates a new timeline_id and a JWT containing it."""
    timeline_id = str(uuid.uuid4())
    payload = {
        "timeline_id": timeline_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=6)
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token, timeline_id


def decode_timeline_token(token: str):
    """Extracts timeline_id from a JWT. Raises if invalid/expired."""
    payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    return payload["timeline_id"]


def strip_exif(image_bytes: bytes) -> bytes:
    """Removes EXIF data (GPS, timestamps) from an image."""
    image = Image.open(io.BytesIO(image_bytes))
    data = list(image.getdata())
    clean_image = Image.new(image.mode, image.size)
    clean_image.putdata(data)

    output = io.BytesIO()
    clean_image.save(output, format=image.format if image.format else "JPEG")
    return output.getvalue()


def encrypt_bytes(data: bytes) -> bytes:
    """Encrypts file bytes before storage."""
    return fernet.encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    """Decrypts previously encrypted file bytes."""
    return fernet.decrypt(token)