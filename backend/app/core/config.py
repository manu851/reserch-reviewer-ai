from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "ResearchMate AI"
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    database_url: str = (
        "postgresql+psycopg://researchmate:researchmate_local_only"
        "@localhost:5432/researchmate"
    )
    jwt_secret_key: SecretStr = SecretStr("replace-with-a-random-secret-before-authentication")
    access_token_expire_minutes: int = 30
    max_upload_size_mb: int = 25
    max_pdf_pages: int = 600
    max_upload_files_per_request: int = 10
    upload_directory: Path = BACKEND_ROOT / "storage" / "uploads"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    openai_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    openai_model: str = "gpt-6-luna"
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_model: str = "openai/gpt-oss-20b"
    analysis_provider: str = "openai"
    summary_provider: str = "gemini"
    verifier_provider: str = "groq"
    max_ai_input_chars: int = 80_000
    max_daily_ai_requests_per_user: int = 20
    max_daily_ai_cost_usd_per_user: float = 2.0
    openai_input_cost_per_million: float = 0.1
    openai_output_cost_per_million: float = 0.5
    gemini_input_cost_per_million: float = 0.3
    gemini_output_cost_per_million: float = 2.5
    groq_input_cost_per_million: float = 0.17
    groq_output_cost_per_million: float = 0.36
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    use_sentence_transformers: bool = True

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.access_token_expire_minutes < 1:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be at least 1")
        if self.app_env.lower() == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if secret == "replace-with-a-random-secret-before-authentication" or len(secret) < 32:
                raise ValueError("Production requires a JWT_SECRET_KEY of at least 32 characters")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
