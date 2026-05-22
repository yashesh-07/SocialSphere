from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    PROJECT_NAME: str = "SocialSphere"
    ENVIRONMENT: str = "LOCAL"

    # Postgres Data Connections
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int

    # Redis Configurations
    REDIS_HOST: str
    REDIS_PORT: int

    # RabbitMQ Configurations
    RABBITMQ_HOST: str
    RABBITMQ_PORT: int

    # Architectural Rules Thresholds
    CELEBRITY_THRESHOLD: int = 25000
    MAX_FEED_LIMIT: int = 20

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    @property
    def redis_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @property
    def celery_broker_url(self) -> str:
        return f"amqp://guest:guest@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}//"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

# Instantiated Singleton for cross-file imports
settings = Settings()