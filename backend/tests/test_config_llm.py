from types import SimpleNamespace

import pytest

from app.config import ConfigError, Settings
from app.llm import MAX_TOKENS, MIMO_BASE_URL, AnthropicLLM, OpenAICompatLLM, UnavailableLLM, build_llm


def test_defaults():
    s = Settings.from_env({})
    assert (s.llm_provider, s.top_k, s.chunk_size, s.chunk_overlap) == ("anthropic", 5, 800, 150)
    assert s.embedding_model == "BAAI/bge-small-en-v1.5"


def test_env_overrides_defaults():
    s = Settings.from_env(
        {"EMBEDDING_MODEL": "m", "LLM_PROVIDER": "OpenAI", "TOP_K": "8", "OPENAI_BASE_URL": "http://localhost:11434/v1"}
    )
    assert (s.embedding_model, s.llm_provider, s.top_k, s.openai_base_url) == ("m", "openai", 8, "http://localhost:11434/v1")


@pytest.mark.parametrize(
    "env,message",
    [
        ({"TOP_K": "many"}, "TOP_K must be a whole number"),
        ({"TOP_K": "0"}, "TOP_K must be 1 or more"),
        ({"CHUNK_SIZE": "100", "CHUNK_OVERLAP": "100"}, "CHUNK_OVERLAP must be smaller"),
    ],
)
def test_bad_numbers_are_refused(env, message):
    with pytest.raises(ConfigError, match=message):
        Settings.from_env(env)


def test_anthropic_needs_a_key():
    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
        build_llm(Settings.from_env({}))


def test_anthropic_is_built_with_the_default_model():
    llm = build_llm(Settings.from_env({"ANTHROPIC_API_KEY": "k"}))
    assert isinstance(llm, AnthropicLLM)
    assert llm._model == "claude-sonnet-5-5"


def test_openai_needs_a_model_and_a_key_or_base_url():
    with pytest.raises(ConfigError, match="LLM_MODEL"):
        build_llm(Settings.from_env({"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "k"}))
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        build_llm(Settings.from_env({"LLM_PROVIDER": "openai", "LLM_MODEL": "m"}))


def test_openai_compatible_local_server_needs_no_key():
    llm = build_llm(Settings.from_env({"LLM_PROVIDER": "openai", "LLM_MODEL": "llama3", "OPENAI_BASE_URL": "http://x/v1"}))
    assert isinstance(llm, OpenAICompatLLM)


def test_unknown_provider_is_refused():
    with pytest.raises(ConfigError, match="anthropic', 'openai', or 'mimo"):
        build_llm(Settings.from_env({"LLM_PROVIDER": "other"}))


def test_unavailable_llm_raises_its_message_when_used():
    with pytest.raises(ConfigError, match="set it up"):
        list(UnavailableLLM("set it up").stream("s", "u"))


class FakeCompletions:
    def __init__(self):
        self.kwargs = {}

    def create(self, **kwargs):
        self.kwargs = kwargs
        delta = lambda text: SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])
        return iter([delta("a"), SimpleNamespace(choices=[]), delta(None), delta("b")])


def with_fake_client(llm):
    fake = FakeCompletions()
    llm._client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return fake


def test_mimo_needs_a_model_and_a_key():
    with pytest.raises(ConfigError, match="LLM_MODEL"):
        build_llm(Settings.from_env({"LLM_PROVIDER": "mimo", "MIMO_API_KEY": "k"}))
    with pytest.raises(ConfigError, match="MIMO_API_KEY"):
        build_llm(Settings.from_env({"LLM_PROVIDER": "mimo", "LLM_MODEL": "m"}))


def test_mimo_uses_its_public_endpoint_by_default():
    llm = build_llm(Settings.from_env({"LLM_PROVIDER": "MiMo", "LLM_MODEL": "m", "MIMO_API_KEY": "k"}))
    assert isinstance(llm, OpenAICompatLLM)
    assert str(llm._client.base_url).rstrip("/") == MIMO_BASE_URL


def test_mimo_base_url_can_be_changed():
    env = {"LLM_PROVIDER": "mimo", "LLM_MODEL": "m", "MIMO_API_KEY": "k", "MIMO_BASE_URL": "http://tokenplan.test/v1"}
    assert str(build_llm(Settings.from_env(env))._client.base_url).rstrip("/") == "http://tokenplan.test/v1"


def test_mimo_sends_max_completion_tokens_and_streams_text_only():
    llm = build_llm(Settings.from_env({"LLM_PROVIDER": "mimo", "LLM_MODEL": "m", "MIMO_API_KEY": "k"}))
    fake = with_fake_client(llm)
    assert "".join(llm.stream("sys", "user")) == "ab"
    assert fake.kwargs["max_completion_tokens"] == MAX_TOKENS
    assert "max_tokens" not in fake.kwargs and fake.kwargs["stream"] is True


def test_openai_sends_max_tokens():
    llm = build_llm(Settings.from_env({"LLM_PROVIDER": "openai", "LLM_MODEL": "m", "OPENAI_API_KEY": "k"}))
    fake = with_fake_client(llm)
    list(llm.stream("sys", "user"))
    assert fake.kwargs["max_tokens"] == MAX_TOKENS and "max_completion_tokens" not in fake.kwargs
