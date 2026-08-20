import os
import io
import json
from typing import Optional
from PIL import Image
import fitz  # PyMuPDF
import httpx
from models.schemas import DocumentExtractionResult

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    pytesseract = None
    TESSERACT_AVAILABLE = False


class DocumentExtractor:
    def __init__(self):
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.openrouter_base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        self.model = os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")

    def extract_text_from_pdf(self, pdf_bytes: bytes) -> str:
        text = ""
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page in doc:
            text += page.get_text()
        doc.close()
        if not text.strip() and TESSERACT_AVAILABLE:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                text += pytesseract.image_to_string(img)
            doc.close()
        return text

    def extract_text_from_image(self, image_bytes: bytes) -> str:
        img = Image.open(io.BytesIO(image_bytes))
        if TESSERACT_AVAILABLE:
            return pytesseract.image_to_string(img)
        return ""

    def extract_text(self, file_bytes: bytes, filename: str) -> str:
        ext = filename.lower().split(".")[-1]
        if ext == "pdf":
            return self.extract_text_from_pdf(file_bytes)
        elif ext in ["png", "jpg", "jpeg", "tiff", "bmp"]:
            return self.extract_text_from_image(file_bytes)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    async def extract_fees_with_llm(self, text: str) -> dict[str, float]:
        if not self.openrouter_api_key:
            return {}

        prompt = f"""Extract any legal cost/fee figures mentioned in this document. Look for:
- Court fees (fixed amounts or percentages)
- Advocate/lawyer fees (per hearing, total, retainer)
- Filing fees, stamp duty, process fees
- Any specific rupee amounts related to legal proceedings

Document text:
{text[:8000]}

Return ONLY a JSON object with route identifiers as keys and fee amounts in INR as values.
Use these route identifiers exactly: "lok_adalat", "consumer_forum", "civil_court", "high_court_writ"
If a route's fees are not mentioned, omit it from the JSON.
Example: {{"civil_court": 150000, "consumer_forum": 5000}}"""

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.openrouter_base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.openrouter_api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://nyaya360.com",
                        "X-Title": "Nyaya360 Legal ROI Calculator"
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": "You are a legal document analyzer. Extract only numerical fee/cost figures. Return valid JSON only."},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.1,
                        "max_tokens": 500
                    }
                )
                response.raise_for_status()
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()

                if content.startswith("```json"):
                    content = content[7:-3].strip()
                elif content.startswith("```"):
                    content = content[3:-3].strip()

                fees = json.loads(content)
                return {k: float(v) for k, v in fees.items() if isinstance(v, (int, float))}
        except Exception:
            return {}

    async def process_document(self, file_bytes: bytes, filename: str) -> DocumentExtractionResult:
        text = self.extract_text(file_bytes, filename)
        fees = await self.extract_fees_with_llm(text)
        return DocumentExtractionResult(
            extracted_fees=fees,
            raw_text=text[:2000],
            confidence=0.8 if fees else 0.3
        )