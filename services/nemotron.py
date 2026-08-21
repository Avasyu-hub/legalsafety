import json

import httpx
from pydantic import BaseModel

from config import settings


class ProvenanceClaim(BaseModel):
    claim: str
    exact_quote: str


class ProvenanceResponse(BaseModel):
    summary: str
    is_verifiable: bool
    provenance_claims: list[ProvenanceClaim]


class NemotronClient:
    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ):
        self.api_url = api_url or settings.nemotron_api_url
        self.api_key = api_key or settings.nemotron_api_key
        self.model = model or settings.nemotron_model
        self.timeout = timeout or settings.nemotron_timeout
        self._client = httpx.AsyncClient(timeout=self.timeout)

    async def extract_provenance(self, document_text: str, query: str) -> ProvenanceResponse:
        system_prompt = """You are a precise legal document analyzer. Your task is to extract information from the provided document text to answer the user's query.

STRICT RULES:
1. Every claim you make MUST be backed by a VERBATIM quote from the document text
2. Do not infer, paraphrase, or add information not explicitly present in the text
3. If the document does not contain information to answer the query, state that clearly
4. Return ONLY valid JSON matching the specified schema

Output format (JSON only):
{
  "summary": "Concise answer to the query based ONLY on document content",
  "is_verifiable": true/false,
  "provenance_claims": [
    {"claim": "Specific claim made", "exact_quote": "Verbatim text from document supporting this claim"},
    ...
  ]
}

If no relevant information is found, return:
{
  "summary": "The document does not contain information to answer this query.",
  "is_verifiable": false,
  "provenance_claims": []
}"""

        user_prompt = f"""Document text:
{document_text}

Query: {query}

Extract the answer with verbatim quotes from the document."""

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        response = await self._client.post(
            self.api_url,
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return ProvenanceResponse(**parsed)

    async def close(self):
        await self._client.aclose()


nemotron_client = NemotronClient()