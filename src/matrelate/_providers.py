"""Provider clients for the built-in extraction scenes."""

from os import environ
from pathlib import Path
from urllib.parse import urlsplit

from .dotenv import dotenv_values

NODES = ("extract_skeleton", "check_skeleton", "extract_global_dim", "extract_fact_table")
PROVIDERS = ("qwen", "deepseek", "google")
MODELS = {"qwen": "qwen3.7-max", "deepseek": "deepseek-v4-flash", "google": "gemini-3.5-flash"}


def create_node_models(provider, *, welding=False):
    if provider not in PROVIDERS:
        raise ValueError(f"Unsupported model provider: {provider!r}")
    if welding and provider != "qwen":
        raise ValueError("The default welding adapter uses Qwen. In Python, pass an llm or node_llms to use another adapter.")

    key_name = f"{provider.upper()}_API_KEY"
    dotenv_path = Path.cwd() / ".env"
    key = environ.get(key_name) or dotenv_values(dotenv_path=dotenv_path).get(key_name)
    if not key:
        raise ValueError(f"Set {key_name} in your environment or in {dotenv_path}.")

    if provider == "qwen":
        from langchain_community.chat_models import ChatTongyi

        if welding:
            from .welding._settings import NODE_TEMPERATURES

            return {
                node: ChatTongyi(
                    model_name="qwen3-max", api_key=key,
                    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                    temperature=temperature, max_tokens=65536,
                )
                for node, temperature in NODE_TEMPERATURES.items()
            }
        return {
            node: ChatTongyi(
                model_name=MODELS["qwen"], api_key=key,
                model_kwargs={"temperature": 0, "max_tokens": 65536, "enable_thinking": True},
            )
            for node in NODES
        }
    if provider == "deepseek":
        from langchain_deepseek import ChatDeepSeek

        return {
            node: ChatDeepSeek(model_name=MODELS["deepseek"], api_key=key,
                              base_url="https://api.deepseek.com", temperature=0,
                              max_tokens=65536, extra_body={"thinking": {"type": "enabled"}})
            for node in NODES
        }

    from langchain_google_genai import ChatGoogleGenerativeAI

    return {
        node: ChatGoogleGenerativeAI(model=MODELS["google"], api_key=key, temperature=0, max_tokens=65536)
        for node in NODES
    }


def create_configured_model(
    *,
    provider: str,
    base_url: str,
    model: str,
    dotenv_path: str | Path,
    api_key: str | None = None,
    api_key_env: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 65536,
    enable_thinking: bool = True,
    timeout: float = 180,
    max_retries: int = 0,
    trust_env: bool = False,
):
    """Create a model with an explicit key or a key resolved from local settings."""
    if provider not in {"qwen", "deepseek", "google", "custom"}:
        raise ValueError(f"Unsupported model provider: {provider}")
    if api_key is None:
        key_name = api_key_env or f"{provider.upper()}_API_KEY"
        api_key = environ.get(key_name) or dotenv_values(dotenv_path=dotenv_path).get(key_name)
        if not api_key:
            raise ValueError(f"Set api_settings['api_key'] or configure {key_name} in the environment or in {dotenv_path}.")
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("The API key must be non-empty text.")

    client_options = {
        "model": model,
        "base_url": base_url,
        "api_key": api_key.strip(),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "timeout": timeout,
        "max_retries": max_retries,
    }
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            **client_options, vertexai=False,
            client_args={"trust_env": trust_env, "follow_redirects": False},
        )

    import httpx
    from langchain_openai import ChatOpenAI

    class CompatibleChatOpenAI(ChatOpenAI):
        def _get_request_payload(self, input_, *, stop=None, **kwargs):
            payload = super()._get_request_payload(input_, stop=stop, **kwargs)
            if "max_completion_tokens" in payload:
                payload["max_tokens"] = payload.pop("max_completion_tokens")
            return payload

    extra_body = {}
    if provider == "qwen":
        extra_body["enable_thinking"] = enable_thinking
    elif provider == "deepseek":
        extra_body["thinking"] = {"type": "enabled" if enable_thinking else "disabled"}

    adapter = ChatOpenAI if urlsplit(base_url).hostname == "api.openai.com" else CompatibleChatOpenAI
    http_options = {
        "timeout": timeout,
        "trust_env": trust_env,
        "follow_redirects": False,
    }
    return adapter(
        **client_options, extra_body=extra_body,
        http_client=httpx.Client(**http_options),
        http_async_client=httpx.AsyncClient(**http_options),
    )
