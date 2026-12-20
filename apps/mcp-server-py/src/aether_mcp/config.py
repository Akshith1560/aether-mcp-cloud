from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Scope = Literal["read", "write", "admin"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AETHER_", hide_input_in_errors=True)
    name: str = Field(default="AetherMCP Cloud", min_length=1)
    key_hash: str = Field(pattern=r"^[a-f0-9]{64}$", repr=False)
    scopes: str = Field(
        default="read", pattern=r"^(read|write|admin)(,(read|write|admin))*$"
    )
    rate_limit: int = Field(default=60, ge=1, le=100000)
