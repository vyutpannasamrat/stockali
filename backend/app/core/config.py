from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Database (loaded from .env; no password hardcoded in source)
    database_url: str = "postgresql+asyncpg://localhost:5432/stockali"

    # Security (loaded from .env)
    secret_key: str = ""
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # App
    environment: str = "development"
    cors_origins: str = "http://localhost:3000"
    data_is_synthetic: bool = True
    random_seed: int = 42

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
