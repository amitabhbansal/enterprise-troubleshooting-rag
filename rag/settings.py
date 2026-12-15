from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
    env_prefix="SERVICENOW_",
    env_file=".env",
    env_file_encoding="utf-8",
    )

    base_url: HttpUrl = "https://servicenow.test"
    timeout_seconds: float = Field(default=10.0, gt=0)