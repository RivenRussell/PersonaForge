import httpx
import pytest

from personaforge.services.embeddings import OpenAICompatibleEmbeddingProvider


@pytest.mark.asyncio
async def test_openai_compatible_embedding_provider_posts_to_embeddings_endpoint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/embeddings"
        assert request.headers["Authorization"] == "Bearer sk-embed"
        payload = request.read().decode("utf-8")
        assert "BAAI/bge-m3" in payload
        assert "Alice likes tea." in payload
        return httpx.Response(200, json={"data": [{"embedding": [0.1, 0.2, 0.3]}]})

    provider = OpenAICompatibleEmbeddingProvider(
        base_url="https://api.siliconflow.cn/v1",
        api_key="sk-embed",
        model="BAAI/bge-m3",
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="https://api.siliconflow.cn/v1"
        ),
    )

    embedding = await provider.embed_async("Alice likes tea.")

    assert embedding == [0.1, 0.2, 0.3]
