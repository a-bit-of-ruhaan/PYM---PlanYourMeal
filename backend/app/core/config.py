from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_CONFIG = {
    "name": "PYM (PlanYourMeal)",
    "tagline": "Warm student meal planning & real sabzi mandi budgeting.",
    "version": "1.0.0",
}


class Settings(BaseSettings):
    database_url: str = Field(min_length=1)
    jwt_secret_key: SecretStr = Field(min_length=32)
    gemini_api_key: SecretStr = Field(min_length=1)
    gemini_model: str = "gemini-3.8-flash"
    environment: str = "development"
    cors_origins: str = "http://localhost:8081,http://127.0.0.1:8081"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                try:
                    import json
                    parsed = json.loads(stripped)
                    if isinstance(parsed, list):
                        return ",".join(str(origin).strip() for origin in parsed if str(origin).strip())
                except json.JSONDecodeError:
                    pass
            return ",".join(origin.strip() for origin in stripped.split(",") if origin.strip())
        return value

    @field_validator("jwt_secret_key", "gemini_api_key")
    @classmethod
    def reject_example_secrets(cls, value: SecretStr) -> SecretStr:
        normalized = value.get_secret_value().strip().lower()
        if not normalized or "replace-with" in normalized or "your-api-key" in normalized:
            raise ValueError("Replace example credentials with real server-side secrets.")
        return value

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
