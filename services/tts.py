import os
import uuid
from pathlib import Path
from typing import Optional

import httpx
import aiofiles

from config import settings


class SarvamTTSClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.sarvam.ai",
        timeout: float = 30.0,
    ):
        self.api_key = api_key or settings.sarvam_api_key
        self.base_url = base_url
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=self.timeout)
        self.audio_dir = Path("./audio_cache")
        self.audio_dir.mkdir(exist_ok=True)

    VOICE_MAP = {
        "en": {"lang_code": "en-IN"},
        "hi": {"lang_code": "hi-IN"},
        "ta": {"lang_code": "ta-IN"},
        "te": {"lang_code": "te-IN"},
        "kn": {"lang_code": "kn-IN"},
        "ml": {"lang_code": "ml-IN"},
        "bn": {"lang_code": "bn-IN"},
        "gu": {"lang_code": "gu-IN"},
        "mr": {"lang_code": "mr-IN"},
        "pa": {"lang_code": "pa-IN"},
        "or": {"lang_code": "od-IN"},
        "as": {"lang_code": "as-IN"},
    }

    SPEAKER_VOICE = {
        "judge": "aditya",
        "lawyer": "priya",
        "mascot": "simran",
    }

    def get_voice_and_lang(self, language: str, speaker: str) -> tuple[str, str]:
        lang_info = self.VOICE_MAP.get(language.lower(), self.VOICE_MAP["en"])
        voice = self.SPEAKER_VOICE.get(speaker, self.SPEAKER_VOICE["mascot"])
        return voice, lang_info["lang_code"]

    async def synthesize(
        self,
        text: str,
        language: str,
        speaker: str,
    ) -> Optional[str]:
        if not self.api_key:
            return None

        voice, lang_code = self.get_voice_and_lang(language, speaker)

        payload = {
            "inputs": [text],
            "target_language_code": lang_code,
            "speaker": voice,
            "model": "bulbul:v3",
            "enable_preprocessing": True,
        }

        headers = {
            "api-subscription-key": self.api_key,
            "Content-Type": "application/json",
        }

        try:
            response = await self._client.post(
                f"{self.base_url}/text-to-speech",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

            audio_base64 = data.get("audios", [None])[0]
            if not audio_base64:
                return None

            import base64
            audio_bytes = base64.b64decode(audio_base64)

            filename = f"{speaker}_{uuid.uuid4().hex[:8]}.wav"
            filepath = self.audio_dir / filename

            async with aiofiles.open(filepath, "wb") as f:
                await f.write(audio_bytes)

            return f"/audio/{filename}"

        except Exception as e:
            print(f"TTS Error for {speaker} ({language}): {e}")
            return None

    async def close(self):
        await self._client.aclose()


sarvam_tts_client = SarvamTTSClient()