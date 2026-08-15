# Nyaya360 Legal DNA API

Backend-only FastAPI module that turns an unstructured legal story (text or voice)
into a structured Legal DNA summary. Voice uses Sarvam's Saaras v3 REST speech-to-text
API; its synchronous endpoint is intended for clips up to 30 seconds.

## Setup and run

1. Use Python 3.11+ and install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Keep `SARVAM_API_KEY=...` in the existing `.env` file. It is ignored by Git.

3. Start the server from the repository root:

   ```bash
   uvicorn app.main:app --reload
   ```

Interactive API documentation is at `http://127.0.0.1:8000/docs`.

## Test text extraction

```bash
curl -X POST http://127.0.0.1:8000/api/legal-dna/text \
  -H "Content-Type: application/json" \
  -d '{"userStory":"I am Anita Sharma. On 12/05/2025 I bought a defective phone for Rs. 15000. Currently the seller refuses my refund.","language":"en"}'
```

## Test voice extraction

Sarvam's REST STT accepts supported audio formats such as WAV, MP3, M4A and WebM.
Keep the clip at or below 30 seconds.

```bash
curl -X POST http://127.0.0.1:8000/api/legal-dna/voice \
  -F "audio=@sample.mp3" \
  -F "language=hinglish"
```

Run the text tests with `pytest`.
