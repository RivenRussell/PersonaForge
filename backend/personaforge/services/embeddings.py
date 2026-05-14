import asyncio

import httpx


class EmbeddingProviderError(RuntimeError):
    pass


class OpenAICompatibleEmbeddingProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_seconds: int = 30,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.model = model
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._client = client

    async def embed_async(self, text: str) -> list[float]:
        payload = {
            "model": self.model,
            "input": text,
            "encoding_format": "float",
        }
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        close_client = False
        client = self._client
        if client is None:
            close_client = True
            client = httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout_seconds)
        try:
            response = await client.post(
                "/embeddings",
                json=payload,
                headers=headers,
                timeout=self._timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
            embedding = data["data"][0]["embedding"]
            if not isinstance(embedding, list) or not all(
                isinstance(value, int | float) for value in embedding
            ):
                raise EmbeddingProviderError("Embedding provider returned invalid embedding.")
            return [float(value) for value in embedding]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise EmbeddingProviderError("Embedding provider returned invalid JSON.") from exc
        except httpx.TimeoutException as exc:
            raise EmbeddingProviderError("Embedding provider connection timed out.") from exc
        except httpx.HTTPStatusError as exc:
            raise EmbeddingProviderError("Embedding provider request failed.") from exc
        except httpx.HTTPError as exc:
            raise EmbeddingProviderError("Embedding provider network error.") from exc
        finally:
            if close_client:
                await client.aclose()

    def embed(self, text: str) -> list[float]:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.embed_async(text))
        raise EmbeddingProviderError("Synchronous embedding calls cannot run inside an event loop.")
