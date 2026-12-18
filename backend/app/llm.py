"""LLM providers. Each one streams text pieces."""

from collections.abc import Iterator
from typing import Protocol

from app.config import ConfigError, Settings

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
MIMO_BASE_URL = "https://api.xiaomimimo.com/v1"
MAX_TOKENS = 1024


class LLM(Protocol):
    def stream(self, system: str, user: str) -> Iterator[str]: ...


class AnthropicLLM:
    def __init__(self, model: str, api_key: str) -> None:
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def stream(self, system: str, user: str) -> Iterator[str]:
        with self._client.messages.stream(
            model=self._model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            yield from stream.text_stream


class OpenAICompatLLM:
    """OpenAI, or any server with the same API (Xiaomi MiMo, Ollama, OpenRouter, Groq, vLLM) through a base URL."""

    def __init__(self, model: str, api_key: str, base_url: str, limit_param: str = "max_tokens") -> None:
        import openai

        self._client = openai.OpenAI(api_key=api_key or "not-needed", base_url=base_url or None)
        self._model = model
        self._limit_param = limit_param  # servers differ: "max_tokens" or "max_completion_tokens"

    def stream(self, system: str, user: str) -> Iterator[str]:
        response = self._client.chat.completions.create(
            model=self._model,
            stream=True,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **{self._limit_param: MAX_TOKENS},
        )
        for chunk in response:
            if chunk.choices and (text := chunk.choices[0].delta.content):
                yield text


class UnavailableLLM:
    """Stands in when the provider is not configured. Asking fails with a message that says what to set."""

    def __init__(self, message: str) -> None:
        self._message = message

    def stream(self, system: str, user: str) -> Iterator[str]:
        raise ConfigError(self._message)
        yield  # makes this a generator


def build_llm(s: Settings) -> LLM:
    if s.llm_provider == "anthropic":
        if not s.anthropic_api_key:
            raise ConfigError("The language model is not set up. Set ANTHROPIC_API_KEY, then restart the API.")
        return AnthropicLLM(s.llm_model or DEFAULT_ANTHROPIC_MODEL, s.anthropic_api_key)
    if s.llm_provider == "openai":
        if not s.llm_model:
            raise ConfigError("The language model is not set up. Set LLM_MODEL (for example gpt-4o-mini), then restart the API.")
        if not s.openai_api_key and not s.openai_base_url:
            raise ConfigError("The language model is not set up. Set OPENAI_API_KEY, or OPENAI_BASE_URL for a local server.")
        return OpenAICompatLLM(s.llm_model, s.openai_api_key, s.openai_base_url)
    if s.llm_provider == "mimo":
        if not s.llm_model:
            raise ConfigError("The language model is not set up. Set LLM_MODEL (for example mimo-v2.6-pro), then restart the API.")
        if not s.mimo_api_key:
            raise ConfigError("The language model is not set up. Set MIMO_API_KEY, then restart the API.")
        return OpenAICompatLLM(s.llm_model, s.mimo_api_key, s.mimo_base_url or MIMO_BASE_URL, "max_completion_tokens")
    raise ConfigError(f"LLM_PROVIDER must be 'anthropic', 'openai', or 'mimo', got {s.llm_provider!r}")
