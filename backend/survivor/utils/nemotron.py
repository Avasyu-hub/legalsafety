import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=os.getenv("NVIDIA_API_KEY")
)

MODEL = "nvidia/nemotron-3-ultra-550b-a55b"


def translate_medical_to_legal(medical_text: str) -> str:
    """
    Translates medical jargon (e.g. 'orbital fracture') into
    corresponding legal statute language for case documentation.
    """
    prompt = f"""
You are a legal-medical translation assistant. Given the following medical report text,
identify the injuries described and map them to relevant legal statute language
(e.g. grievous hurt, assault causing bodily harm) as would be used in a domestic
violence case filing. Be factual and concise.

MEDICAL REPORT TEXT:
{medical_text}

Return a clear, structured explanation of the injuries and their corresponding
legal statute relevance.
"""
    completion = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=800,
    )
    return completion.choices[0].message.content