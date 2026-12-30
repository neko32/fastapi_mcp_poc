"""Settings loaded from ``ORDER_POC_*`` environment variables or ``.env``."""

from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_BYTES = 32


class Settings(BaseSettings):
    """Runtime configuration. The secret never appears in ``repr``."""

    model_config = SettingsConfigDict(env_prefix="ORDER_POC_", env_file=".env", extra="ignore")

    jwt_secret: SecretStr
    jwt_issuer: str = "order-mcp-poc"
    jwt_audience: str = "order-mcp-poc-api"
    jwt_ttl_seconds: Annotated[int, Field(ge=60, le=86_400)] = 900

    @field_validator("jwt_secret")
    @classmethod
    def _secret_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < MIN_SECRET_BYTES:
            msg = f"jwt_secret must be at least {MIN_SECRET_BYTES} bytes for HS256"
            raise ValueError(msg)
        return value
