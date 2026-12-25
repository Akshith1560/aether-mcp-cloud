from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Scope = Literal["read", "write", "admin"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AETHER_", hide_input_in_errors=True, populate_by_name=True
    )
    name: str = Field(default="AetherMCP Cloud", min_length=1)
    key_hash: str = Field(pattern=r"^[a-f0-9]{64}$", repr=False)
    scopes: str = Field(
        default="read", pattern=r"^(read|write|admin)(,(read|write|admin))*$"
    )
    rate_limit: int = Field(default=60, ge=1, le=100000)
    database_url: SecretStr | None = Field(
        default=None, validation_alias="DATABASE_URL"
    )
    redis_url: SecretStr | None = Field(default=None, validation_alias="REDIS_URL")
    enable_legacy_dcr: bool = True
    cimd_allowed_hosts: str = ""

    @field_validator("database_url", "redis_url")
    @classmethod
    def nonempty(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().strip():
            raise ValueError("Unset unused storage URLs instead of passing blanks")
        return value
