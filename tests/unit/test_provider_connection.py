import httpx
import pytest

from personaforge.schemas.providers import ProviderConfig
from personaforge.services.providers import ProviderConnectionTester


@pytest.mark.asyncio
async def test_connection_tester_reports_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/models"
        return httpx.Response(200, json={"data": [{"id": "chat"}, {"id": "embed"}]})

    tester = ProviderConnectionTester(
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.example.com/v1"
        )
    )
    result = await tester.test(
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-test",
            chat_model="chat",
            embedding_provider_type="cloud",
            embedding_base_url="https://api.example.com/v1",
            embedding_api_key="sk-embed",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        )
    )

    assert result.ok is True


@pytest.mark.asyncio
async def test_connection_tester_sanitizes_401() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "bad key sk-secret"}})

    tester = ProviderConnectionTester(
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.example.com/v1"
        )
    )
    result = await tester.test(
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-secret",
            chat_model="chat",
            embedding_provider_type="cloud",
            embedding_base_url="https://api.example.com/v1",
            embedding_api_key="sk-secret",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        )
    )

    assert result.ok is False
    assert "sk-secret" not in result.message
    assert "authentication" in result.message.lower()


@pytest.mark.asyncio
async def test_connection_tester_checks_separate_embedding_models_endpoint() -> None:
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "chat"}]})
        return httpx.Response(404)

    tester = ProviderConnectionTester(
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.example.com/v1"
        )
    )
    result = await tester.test(
        ProviderConfig(
            provider_type="cloud",
            base_url="https://chat.example.com/v1",
            api_key="sk-chat",
            chat_model="chat",
            embedding_provider_type="cloud",
            embedding_base_url="https://api.example.com/v1",
            embedding_api_key="sk-embed",
            embedding_model="BAAI/bge-m3",
            cloud_privacy_confirmed=True,
        )
    )

    assert result.ok is False
    assert "/v1/models" in seen_paths
