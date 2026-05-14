import json

import httpx
import pytest

from personaforge.services.chat import (
    ChatProviderError,
    OpenAICompatibleChatProvider,
    build_chat_completion_payload,
)


def test_deepseek_v4_flash_payload_disables_thinking() -> None:
    payload = build_chat_completion_payload(
        base_url="https://api.example.com/v1",
        chat_model="deepseek-v4-flash",
        messages=[{"role": "user", "content": "ping"}],
    )

    assert payload["thinking"] == {"type": "disabled"}


def test_deepseek_host_payload_disables_thinking() -> None:
    payload = build_chat_completion_payload(
        base_url="https://api.deepseek.com",
        chat_model="other-chat",
        messages=[{"role": "user", "content": "ping"}],
    )

    assert payload["thinking"] == {"type": "disabled"}


def test_non_deepseek_payload_omits_thinking() -> None:
    payload = build_chat_completion_payload(
        base_url="https://api.example.com/v1",
        chat_model="chat",
        messages=[{"role": "user", "content": "ping"}],
    )

    assert "thinking" not in payload


def test_openai_compatible_chat_provider_posts_and_parses_answer() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["authorization"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-safe-id",
                "choices": [{"message": {"content": "pong"}}],
            },
        )

    provider = OpenAICompatibleChatProvider(
        provider_type="cloud",
        base_url="https://api.deepseek.com",
        api_key="sk-secret",
        model="deepseek-v4-flash",
        client=httpx.Client(transport=httpx.MockTransport(handler), base_url="https://api.deepseek.com"),
    )

    result = provider.chat([{"role": "user", "content": "ping"}])

    assert captured["path"] == "/chat/completions"
    assert captured["authorization"] == "Bearer sk-secret"
    assert captured["body"]["thinking"] == {"type": "disabled"}
    assert result == {
        "answer": "pong",
        "metadata": {
            "provider_type": "cloud",
            "model": "deepseek-v4-flash",
            "response_id": "chatcmpl-safe-id",
        },
    }


@pytest.mark.parametrize(
    ("status_code", "message"),
    [
        (401, "Provider authentication failed."),
        (429, "Provider rate limit was reached."),
        (500, "Provider service is unavailable."),
    ],
)
def test_openai_compatible_chat_provider_maps_status_errors(
    status_code: int,
    message: str,
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": {"message": "leaky sk-secret"}})

    provider = OpenAICompatibleChatProvider(
        provider_type="cloud",
        base_url="https://api.example.com/v1",
        api_key="sk-secret",
        model="chat",
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://api.example.com/v1",
        ),
    )

    with pytest.raises(ChatProviderError, match=message):
        provider.chat([{"role": "user", "content": "private prompt"}])


def test_openai_compatible_chat_provider_maps_timeout() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out with private prompt")

    provider = OpenAICompatibleChatProvider(
        provider_type="cloud",
        base_url="https://api.example.com/v1",
        api_key="sk-secret",
        model="chat",
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://api.example.com/v1",
        ),
    )

    with pytest.raises(ChatProviderError, match="Provider timed out."):
        provider.chat([{"role": "user", "content": "private prompt"}])


def test_openai_compatible_chat_provider_maps_network_error() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network failed with sk-secret")

    provider = OpenAICompatibleChatProvider(
        provider_type="cloud",
        base_url="https://api.example.com/v1",
        api_key="sk-secret",
        model="chat",
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://api.example.com/v1",
        ),
    )

    with pytest.raises(ChatProviderError, match="Provider network error."):
        provider.chat([{"role": "user", "content": "private prompt"}])


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"{"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
    ],
)
def test_openai_compatible_chat_provider_maps_invalid_response(response: httpx.Response) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return response

    provider = OpenAICompatibleChatProvider(
        provider_type="cloud",
        base_url="https://api.example.com/v1",
        api_key="sk-secret",
        model="chat",
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://api.example.com/v1",
        ),
    )

    with pytest.raises(ChatProviderError, match="Provider returned invalid response."):
        provider.chat([{"role": "user", "content": "private prompt"}])
