from dataclasses import dataclass
from urllib.parse import urlparse
from typing import Protocol

import httpx


class ChatProvider(Protocol):
    provider_type: str

    def chat(self, messages: list[dict[str, str]]) -> dict:
        ...


class ChatProviderError(RuntimeError):
    pass


def get_chat_provider() -> ChatProvider | None:
    return None


def get_chat_http_client() -> httpx.Client | None:
    return None


def build_chat_completion_payload(
    *,
    base_url: str,
    chat_model: str,
    messages: list[dict[str, str]],
) -> dict:
    payload: dict = {
        "model": chat_model,
        "messages": messages,
    }
    if _is_deepseek_non_thinking_request(base_url=base_url, chat_model=chat_model):
        payload["thinking"] = {"type": "disabled"}
    return payload


@dataclass
class OpenAICompatibleChatProvider:
    provider_type: str
    base_url: str
    api_key: str | None
    model: str
    timeout_seconds: int = 30
    client: httpx.Client | None = None

    def chat(self, messages: list[dict[str, str]]) -> dict:
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        close_client = False
        client = self.client
        if client is None:
            close_client = True
            client = httpx.Client(base_url=self.base_url.rstrip("/"), timeout=self.timeout_seconds)
        try:
            response = client.post(
                "/chat/completions",
                json=build_chat_completion_payload(
                    base_url=self.base_url,
                    chat_model=self.model,
                    messages=messages,
                ),
                headers=headers,
                timeout=self.timeout_seconds,
            )
            if response.status_code == 401:
                raise ChatProviderError("Provider authentication failed.")
            if response.status_code == 429:
                raise ChatProviderError("Provider rate limit was reached.")
            if response.status_code >= 500:
                raise ChatProviderError("Provider service is unavailable.")
            if response.status_code >= 400:
                raise ChatProviderError("Provider request failed.")
            try:
                payload = response.json()
                content = payload["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ChatProviderError("Provider returned invalid response.") from exc
            if not isinstance(content, str) or not content:
                raise ChatProviderError("Provider returned invalid response.")

            metadata = {
                "provider_type": self.provider_type,
                "model": self.model,
            }
            response_id = payload.get("id")
            if isinstance(response_id, str) and response_id:
                metadata["response_id"] = response_id[:80]
            return {"answer": content, "metadata": metadata}
        except ChatProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ChatProviderError("Provider timed out.") from exc
        except httpx.HTTPError as exc:
            raise ChatProviderError("Provider network error.") from exc
        finally:
            if close_client:
                client.close()


class ConfiguredMockChatProvider:
    def __init__(self, provider_type: str, model: str) -> None:
        self.provider_type = provider_type
        self.model = model

    def chat(self, messages: list[dict[str, str]]) -> dict:
        user_message = next((message["content"] for message in reversed(messages) if message["role"] == "user"), "")
        return {
            "answer": f"AI simulation answer: {user_message}",
            "metadata": {"provider_type": self.provider_type, "model": self.model},
        }


def _is_deepseek_non_thinking_request(*, base_url: str, chat_model: str) -> bool:
    host = urlparse(base_url).hostname or ""
    return chat_model == "deepseek-v4-flash" or host.lower() == "api.deepseek.com"
