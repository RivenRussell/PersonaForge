from dataclasses import dataclass
from typing import Protocol


class ChatLikeProvider(Protocol):
    provider_type: str

    def chat(self, messages: list[dict[str, str]]) -> dict:
        ...


@dataclass(frozen=True)
class HybridEnhancer:
    enabled: bool = False
    force_failure_for_tests: bool = False


@dataclass(frozen=True)
class HybridGenerationResult:
    answer: str
    metadata: dict


def run_hybrid_generation(
    *,
    enhancer: HybridEnhancer,
    provider: ChatLikeProvider,
    user_message: str,
    retrieved_candidates: list[dict],
    style_examples: list[dict],
    base_messages: list[dict[str, str]] | None = None,
) -> HybridGenerationResult:
    try:
        if not enhancer.enabled:
            return _baseline_generation(provider, user_message, base_messages=base_messages)
        if enhancer.force_failure_for_tests:
            raise RuntimeError("forced hybrid failure")

        base_system_messages = [message for message in (base_messages or []) if message.get("role") == "system"]
        top_candidates = retrieved_candidates[:20]
        fact_messages = [
            *base_system_messages,
            {
                "role": "system",
                "content": "\u6839\u636e\u68c0\u7d22\u5019\u9009\u5199\u4e00\u4e2a\u4e8b\u5b9e\u53d7\u9650\u8349\u7a3f\uff0c\u53ea\u4f7f\u7528\u5019\u9009\u5185\u5bb9\u3002",
            },
            {
                "role": "user",
                "content": _candidate_text(top_candidates, user_message),
            },
        ]
        draft = provider.chat(fact_messages)
        rewrite_messages = [
            *base_system_messages,
            {
                "role": "system",
                "content": "\u6309\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b\u6539\u5199\u8349\u7a3f\uff1b\u6a21\u4eff\u8bed\u8a00\u4e60\u60ef\u3001\u8bed\u6c14\u3001\u53e5\u5f0f\u3001\u6807\u70b9\u548c\u56de\u590d\u957f\u5ea6\uff1b\u4e0d\u5f97\u65b0\u589e\u4e8b\u5b9e\u3002",
            },
            {
                "role": "user",
                "content": "\n".join(
                    [
                        f"\u7528\u6237\u8bf4\uff1a{user_message}",
                        f"\u4e8b\u5b9e\u8349\u7a3f\uff1a{draft.get('answer', '')}",
                        _style_example_text(style_examples),
                    ]
                ),
            },
        ]
        final = provider.chat(rewrite_messages)
        return HybridGenerationResult(
            answer=str(final.get("answer", "")),
            metadata=dict(final.get("metadata", {})),
        )
    except Exception:
        return _baseline_generation(provider, user_message, base_messages=base_messages)


def _baseline_generation(
    provider: ChatLikeProvider,
    user_message: str,
    *,
    base_messages: list[dict[str, str]] | None = None,
) -> HybridGenerationResult:
    messages = [*(base_messages or []), {"role": "user", "content": user_message}]
    result = provider.chat(messages)
    return HybridGenerationResult(
        answer=str(result.get("answer", "")),
        metadata=dict(result.get("metadata", {})),
    )


def _candidate_text(candidates: list[dict], user_message: str) -> str:
    lines = [f"\u7528\u6237\u8bf4\uff1a{user_message}", "\u68c0\u7d22\u5019\u9009:"]
    lines.extend(str(candidate.get("text", "")) for candidate in candidates)
    return "\n".join(lines)


def _style_example_text(style_examples: list[dict]) -> str:
    if not style_examples:
        return "\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b\uff1a\u6682\u65e0\u3002"
    lines = ["\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b:"]
    for index, example in enumerate(style_examples[:8], start=1):
        previous = str(example.get("previous_message") or "").strip()
        reply = str(example.get("target_reply") or example.get("content") or example.get("text") or "").strip()
        lines.append(f"{index}. \u7528\u6237\u8bf4\uff1a{previous}")
        lines.append(f"   \u8be5\u4eba\u7269\u56de\u590d\uff1a{reply}")
    return "\n".join(lines)
