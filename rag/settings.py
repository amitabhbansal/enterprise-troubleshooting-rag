from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SERVICENOW_",
        env_file=".env",
        env_file_encoding="utf-8",
        dotenv_filtering="match_prefix",
    )

    base_url: HttpUrl = "https://servicenow.test"
    timeout_seconds: float = Field(default=10.0, gt=0)


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DATABASE_",
        env_file=".env",
        env_file_encoding="utf-8",
        dotenv_filtering="match_prefix",
    )

    url: SecretStr = Field(min_length=1)