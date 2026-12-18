"""Settings, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass


class ConfigError(Exception):
    """A setting is missing or wrong. The message tells the user what to set."""


@dataclass(frozen=True)
class Settings:
    database_url: str = "postgresql://postgres:postgres@localhost:5432/askmydocs"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    llm_provider: str = "anthropic"  # "anthropic", "openai", or "mimo"
    llm_model: str = ""  # empty: use the provider default
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""  # any OpenAI-compatible server, for example Ollama
    mimo_api_key: str = ""
    mimo_base_url: str = ""  # empty: the public Xiaomi MiMo endpoint. Token Plan keys need their own URL.
    top_k: int = 5
    chunk_size: int = 800  # characters
    chunk_overlap: int = 150  # characters
    max_upload_mb: int = 20

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        d = cls()

        def text(key: str, default: str) -> str:
            return env.get(key, "").strip() or default

        def number(key: str, default: int) -> int:
            raw = env.get(key, "").strip()
            if not raw:
                return default
            try:
                value = int(raw)
            except ValueError:
                raise ConfigError(f"{key} must be a whole number, got {raw!r}") from None
            if value < 1:
                raise ConfigError(f"{key} must be 1 or more, got {value}")
            return value

        s = cls(
            database_url=text("DATABASE_URL", d.database_url),
            embedding_model=text("EMBEDDING_MODEL", d.embedding_model),
            llm_provider=text("LLM_PROVIDER", d.llm_provider).lower(),
            llm_model=text("LLM_MODEL", d.llm_model),
            anthropic_api_key=text("ANTHROPIC_API_KEY", ""),
            openai_api_key=text("OPENAI_API_KEY", ""),
            openai_base_url=text("OPENAI_BASE_URL", ""),
            mimo_api_key=text("MIMO_API_KEY", ""),
            mimo_base_url=text("MIMO_BASE_URL", ""),
            top_k=number("TOP_K", d.top_k),
            chunk_size=number("CHUNK_SIZE", d.chunk_size),
            chunk_overlap=number("CHUNK_OVERLAP", d.chunk_overlap),
            max_upload_mb=number("MAX_UPLOAD_MB", d.max_upload_mb),
        )
        if s.chunk_overlap >= s.chunk_size:
            raise ConfigError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return s
