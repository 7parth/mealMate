"""Central configuration loaded from environment variables."""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict

# Walk up from this file (app/config.py) to find the .env at the project root
# or the backend directory — whichever exists first.
_here = os.path.dirname(__file__)
_env_candidates = [
    os.path.join(_here, "..", "..", ".env"),   # project root  (WhisperFlow/.env)
    os.path.join(_here, "..", ".env"),          # backend root  (backend/.env)
    ".env",                                     # cwd fallback
]
_env_file = next((p for p in _env_candidates if os.path.isfile(p)), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_env_file, extra="ignore")

    # Database (defaults to local SQLite for keyless single-container / fresh-clone runs;
    # set DATABASE_URL in .env or environment to use Postgres / Neon)
    database_url: str = "sqlite:///./mealmate.db"

    # LLM
    llm_provider: str = "auto"  # auto | groq | openai | anthropic | gemini | sarvam | none
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    sarvam_api_key: str = ""

    # App
    secret_key: str = "dev-secret-change-me"
    backend_port: int = 8000


settings = Settings()
