from openai import OpenAI
from dotenv import load_dotenv
import os

load_dotenv()

nemotron_client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=os.getenv("NVIDIA_API_KEY")
)


def translate_medical_to_legal(medical_text: str) -> str:
    """
    Takes extracted medical report text and translates it into
    relevant legal statutes / penal code language using Nemotron 3.
    """
    prompt = f"""You are a legal assistant helping translate medical injury descriptions into relevant legal statute language for a domestic violence case in India.

Given this medical report text, identify the injuries described and map them to the most relevant Indian Penal Code (IPC) sections that could apply (e.g. grievous hurt, hurt by dangerous weapon, etc). Explain briefly why each section applies.

Medical report text:
\"\"\"{medical_text}\"\"\"

Respond in clear, concise plain English suitable for a legal document."""

    completion = nemotron_client.chat.completions.create(
        model="nvidia/nemotron-3-ultra-550b-a55b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        top_p=0.9,
        max_tokens=1024,
    )

    return completion.choices[0].message.content