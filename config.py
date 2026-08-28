from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    nemotron_api_url: str = "https://api.nvidia.com/v1/chat/completions"
    nemotron_api_key: str = ""
    nemotron_model: str = "nemotron-3-ultra"
    nemotron_timeout: float = 60.0

    openrouter_api_key: str = ""
    sarvam_api_key: str = ""

    sendgrid_api_key: str = ""
    sendgrid_from_email: str = ""

    host: str = "0.0.0.0"
    port: int = 8000


settings = Settings()