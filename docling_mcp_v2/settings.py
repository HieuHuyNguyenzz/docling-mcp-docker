"""Runtime settings for docling-mcp-v2."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_prefix="DOCLING_MCP_V2_",
        env_file=".env",
        extra="ignore",
    )

    output_dir: Path = Path("/tmp/docling-mcp-v2")
    max_inline_chars: int = 200_000


settings = Settings()

