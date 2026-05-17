from dataclasses import dataclass
import json
from typing import Protocol
from urllib.parse import urlparse

import httpx


class ChatProvider(Protocol):
    provider_type: str

    def chat(self, messages: list[dict[str, str]]) -> dict:
        ...


class ChatProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class AssembledChatContext:
    user_message: str
    messages: list[dict[str, str]]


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


def assemble_chat_context(
    *,
    persona_name: str,
    user_message: str,
    wiki_claims: list[dict],
    style_examples: list[dict],
    recent_messages: list[dict[str, str]],
    context_mode: str = "privacy",
) -> AssembledChatContext:
    context_instruction = (
        "\u589e\u5f3a\u4e0a\u4e0b\u6587\u6a21\u5f0f\uff1a\u53ef\u4ee5\u53c2\u8003\u66f4\u591a\u68c0\u7d22\u7247\u6bb5\u548c\u6700\u8fd1\u5bf9\u8bdd\uff0c\u4f46\u4e0d\u8981\u628a\u5b83\u4eec\u5f53\u4f5c\u5b8c\u6574\u804a\u5929\u8bb0\u5f55\u3002"
        if context_mode == "enhanced"
        else "\u9690\u79c1\u4f18\u5148\u6a21\u5f0f\uff1a\u53ea\u4f7f\u7528\u6709\u9650\u68c0\u7d22\u7247\u6bb5\u3001\u76f8\u4f3c\u98ce\u683c\u6837\u4f8b\u548c\u6700\u8fd1\u5bf9\u8bdd\u3002"
    )
    lines = [
        "\u8fd9\u662f PersonaForge \u7684 AI \u6a21\u62df\u5bf9\u8bdd\uff0c\u4e0d\u662f\u771f\u5b9e\u672c\u4eba\u3002",
        f"\u5f53\u524d\u6a21\u62df\u5bf9\u8c61\uff1a{persona_name}",
        context_instruction,
        "\u6838\u5fc3\u4efb\u52a1\uff1a\u6a21\u4eff\u8be5\u4eba\u7269\u4e0a\u4f20\u804a\u5929\u8bb0\u5f55\u4e2d\u7684\u8bed\u8a00\u4e60\u60ef\u3001\u8bed\u6c14\u3001\u53e5\u5f0f\u3001\u6807\u70b9\u3001\u56de\u590d\u957f\u5ea6\u548c\u63a5\u8bdd\u65b9\u5f0f\u3002",
        "\u4f18\u5148\u53c2\u8003\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b\uff1b\u4e0d\u8981\u8f93\u51fa\u901a\u7528\u5ba2\u670d\u5f0f\u5bd2\u6684\uff1b\u4e0d\u8981\u81ea\u79f0 OpenAI\u3001DeepSeek\u3001\u8bed\u8a00\u6a21\u578b\u6216\u539f\u751f AI \u52a9\u624b\uff1b\u4e0d\u8981\u7f16\u9020\u6ca1\u6709\u6765\u6e90\u652f\u6491\u7684\u786e\u5b9a\u4e8b\u5b9e\u3002",
        "\u5f53\u7528\u6237\u8be2\u95ee\u6a21\u578b\u8eab\u4efd\u65f6\uff0c\u8bf4\u660e\u8fd9\u662f PersonaForge \u7684 AI \u6a21\u62df\uff0c\u5e76\u7ee7\u7eed\u4fdd\u6301\u8be5\u4eba\u7269\u7684\u8bf4\u8bdd\u8fb9\u754c\u3002",
        _format_style_examples(style_examples),
        _format_knowledge_claims(wiki_claims),
    ]
    messages = [
        {"role": "system", "content": "\n".join(line for line in lines if line)},
        *recent_messages,
        {"role": "user", "content": user_message},
    ]
    return AssembledChatContext(user_message=user_message, messages=messages)


def _format_style_examples(style_examples: list[dict]) -> str:
    if not style_examples:
        return "\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b\uff1a\u6682\u65e0\u3002\u6837\u4f8b\u4e0d\u8db3\u65f6\u964d\u4f4e\u6a21\u4eff\u5f3a\u5ea6\uff0c\u4e0d\u8981\u5047\u88c5\u5df2\u7ecf\u5b66\u5230\u5145\u5206\u98ce\u683c\u3002"
    lines = ["\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b:"]
    for index, example in enumerate(style_examples[:8], start=1):
        previous = str(example.get("previous_message") or "").strip()
        reply = str(example.get("target_reply") or example.get("content") or example.get("text") or "").strip()
        scenario = example.get("scenario")
        reply_length = example.get("reply_length")
        punctuation = example.get("punctuation")
        lines.append(f"{index}. \u7528\u6237\u8bf4\uff1a{previous}")
        lines.append(f"   \u8be5\u4eba\u7269\u56de\u590d\uff1a{reply}")
        details = []
        if scenario:
            details.append(f"\u573a\u666f={scenario}")
        if reply_length is not None:
            details.append(f"\u957f\u5ea6={reply_length}")
        if isinstance(punctuation, dict) and punctuation:
            details.append(f"\u6807\u70b9={json.dumps(punctuation, ensure_ascii=False)}")
        if details:
            lines.append("   \u7279\u5f81\uff1a" + "\uff1b".join(details))
    return "\n".join(lines)


def _format_knowledge_claims(wiki_claims: list[dict]) -> str:
    snippets = [str(claim.get("text") or claim.get("quote") or "").strip() for claim in wiki_claims]
    snippets = [snippet for snippet in snippets if snippet]
    if not snippets:
        return "\u77e5\u8bc6\u7247\u6bb5\uff1a\u6682\u65e0\u3002"
    return "\u77e5\u8bc6\u7247\u6bb5:\n" + "\n".join(snippets[:12])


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
