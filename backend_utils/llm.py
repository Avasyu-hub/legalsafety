import os
from google import genai
from dotenv import load_dotenv

load_dotenv()

MODEL = "gemini-3.5-flash"
_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key == "your_gemini_api_key_here":
            raise RuntimeError("GEMINI_API_KEY not configured. Please set it in .env file.")
        _client = genai.Client(api_key=api_key)
    return _client


def ask_gemini_with_file(file_path, prompt):
    client = _get_client()
    uploaded_file = client.files.upload(file=file_path)
    response = client.models.generate_content(
        model=MODEL,
        contents=[uploaded_file, prompt]
    )
    return response.text


def ask_gemini_text(prompt):
    client = _get_client()
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )
    return response.text