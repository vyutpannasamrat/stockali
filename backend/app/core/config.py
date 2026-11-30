from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Database (loaded from .env; no password hardcoded in source)
    database_url: str = "postgresql+asyncpg://localhost:5432/stockali"

    # Security (loaded from .env)
    secret_key: str = ""
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    jwt_issuer: str = "stockali-api"
    jwt_audience: str = "stockali-client"

    # App
    environment: str = "development"
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    data_is_synthetic: bool = True
    random_seed: int = 42

    # V3 Lakehouse (MinIO)
    minio_endpoint: str = "http://minio:9000"
    minio_root_user: str = ""
    minio_root_password: str = ""

    # V3 Streaming (Kafka + Apicurio)
    kafka_bootstrap_servers: str = "kafka:9092"
    apicurio_registry_url: str = "http://apicurio:8080/apis/registry/v2"

    # Phase 6 Lightweight Pipeline Scheduler
    pipeline_scheduler_enabled: bool = False
    pipeline_scheduler_interval_seconds: int = 900

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
