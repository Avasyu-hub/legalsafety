# Nyaya360 Legal DNA API

Backend-only FastAPI module that turns an unstructured legal story (text or voice)
into a structured Legal DNA summary using NVIDIA Nemotron 3 Ultra through OpenRouter's
free tier. Voice uses Sarvam's Saaras v3 REST speech-to-text API; its synchronous endpoint
is intended for clips up to 30 seconds.

## Setup and run

1. Use Python 3.11+ and install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Keep `OPENROUTER_API_KEY=...` (and `SARVAM_API_KEY=...` for voice) in the existing `.env` file. It is ignored by Git.

   The selected free model is `nvidia/nemotron-3-ultra-550b-a55b:free`. Free-tier capacity
   is rate-limited and should not receive confidential personal data; see OpenRouter's model page.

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

## Confirm extracted Legal DNA

`POST /api/legal-dna/confirm` accepts the full JSON returned by `/text` or `/voice`,
plus an `answers` object keyed by the questions in `missingData`. It intelligently merges
answers into the structured fields, removes resolved questions from `missingData`, and
returns the same Legal DNA fields with `confirmed: true`. This confirmed payload is the
handoff contract for the Rights Radar module.

Request body:

```json
{
  "disputeType": "consumer complaint",
  "disputeTypeConfidence": "high",
  "claimant": "Anita Sharma",
  "claimantConfidence": "high",
  "respondent": "Unknown",
  "respondentConfidence": "low",
  "amount": null,
  "amountConfidence": "low",
  "keyEvents": [],
  "currentStatus": "Case status is not clearly stated.",
  "currentStatusConfidence": "low",
  "missingData": ["Respondent's identity", "Monetary amount or relief sought"],
  "detectedLanguage": "en",
  "transcribedText": null,
  "answers": {
    "Respondent's identity": "the seller's Instagram handle is @xyzshop",
    "Monetary amount or relief sought": "Rs. 15,000 refund"
  }
}
```

Response body:

```json
{
  "disputeType": "consumer complaint",
  "disputeTypeConfidence": "high",
  "claimant": "Anita Sharma",
  "claimantConfidence": "high",
  "respondent": "@xyzshop",
  "respondentConfidence": "high",
  "amount": 15000.0,
  "amountConfidence": "high",
  "keyEvents": [],
  "currentStatus": "Case status is not clearly stated.",
  "currentStatusConfidence": "low",
  "missingData": [],
  "detectedLanguage": "en",
  "transcribedText": null,
  "confirmed": true
}
```

Run the live OpenRouter integration tests with `pytest`. They require a valid API key and can
be rate-limited by OpenRouter's free daily request cap.

## Automatically proceed to Rights Radar

`POST /api/case/proceed` is the automatic frontend path after the user clicks
**Go Ahead**. Send it the exact same body as `/api/legal-dna/confirm`. It first
confirms and merges the case, then evaluates Rights Radar with that confirmed case.
The response contains both `confirmedCase` and `rightsAnalysis` (`rights` and
`uncertaintyFlags`). If confirmation fails, Rights Radar is not run.
