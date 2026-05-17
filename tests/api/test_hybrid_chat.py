from personaforge.services.chat import assemble_chat_context
from personaforge.services.hybrid_enhancement import HybridEnhancer, run_hybrid_generation


HELLO = "\u4f60\u597d"
HI_REPLY = "\u55ef\uff0c\u6765\u4e86\u3002"
CURRENT_RUSSELL = "\u5f53\u524d\u6a21\u62df\u5bf9\u8c61\uff1aRussell"
SIMILAR_STYLE = "\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b"
USER_SAID = "\u7528\u6237\u8bf4\uff1a"
PERSONA_REPLIED = "\u8be5\u4eba\u7269\u56de\u590d\uff1a"
STYLE_TRAITS = "\u8bed\u8a00\u4e60\u60ef\u3001\u8bed\u6c14\u3001\u53e5\u5f0f\u3001\u6807\u70b9\u3001\u56de\u590d\u957f\u5ea6"
NO_NEW_FACTS = "\u4e0d\u5f97\u65b0\u589e\u4e8b\u5b9e"


class RecordingProvider:
    provider_type = "mock"

    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages: list[dict[str, str]]) -> dict:
        self.calls.append(messages)
        return {"answer": f"answer-{len(self.calls)}", "metadata": {"provider_type": "mock"}}


def test_assemble_chat_context_baseline_is_provider_free() -> None:
    context = assemble_chat_context(
        persona_name="Russell",
        user_message=HELLO,
        wiki_claims=[],
        style_examples=[
            {
                "previous_message": HELLO,
                "target_reply": HI_REPLY,
                "scenario": "casual",
                "reply_length": len(HI_REPLY),
                "punctuation": {"\u3002": 1},
            }
        ],
        recent_messages=[],
        context_mode="privacy",
    )

    payload = str(context.messages)
    assert context.user_message == HELLO
    assert context.messages[-1]["content"] == HELLO
    assert CURRENT_RUSSELL in payload
    assert SIMILAR_STYLE in payload
    assert f"{USER_SAID}{HELLO}" in payload
    assert f"{PERSONA_REPLIED}{HI_REPLY}" in payload
    assert STYLE_TRAITS in payload


def test_hybrid_generation_uses_two_stages_and_forbids_new_facts() -> None:
    provider = RecordingProvider()
    candidates = [{"text": f"candidate-{index}", "score": 1.0 / (index + 1)} for index in range(25)]
    enhancer = HybridEnhancer(enabled=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="hello",
        retrieved_candidates=candidates,
        style_examples=[],
    )

    assert result.answer == "answer-2"
    assert len(provider.calls) == 2
    assert "candidate-20" not in str(provider.calls[0])
    assert NO_NEW_FACTS in str(provider.calls[1])


def test_hybrid_generation_falls_back_to_baseline_on_enhancer_failure() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True, force_failure_for_tests=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="hello",
        retrieved_candidates=[],
        style_examples=[],
        base_messages=[{"role": "system", "content": f"{CURRENT_RUSSELL}\u3002\u4e0d\u8981\u81ea\u79f0\u6a21\u578b\u3002"}],
    )

    assert result.answer == "answer-1"
    assert len(provider.calls) == 1
    assert CURRENT_RUSSELL in str(provider.calls[0])


def test_hybrid_generation_rewrite_stage_includes_style_examples() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message=HELLO,
        retrieved_candidates=[],
        style_examples=[
            {
                "previous_message": HELLO,
                "target_reply": HI_REPLY,
                "reply_length": len(HI_REPLY),
                "punctuation": {"\u3002": 1},
            }
        ],
        base_messages=[{"role": "system", "content": CURRENT_RUSSELL}],
    )

    assert result.answer == "answer-2"
    assert len(provider.calls) == 2
    assert f"{USER_SAID}{HELLO}" in str(provider.calls[1])
    assert f"{PERSONA_REPLIED}{HI_REPLY}" in str(provider.calls[1])
    assert NO_NEW_FACTS in str(provider.calls[1])


def test_hybrid_fallback_preserves_assembled_style_prompt() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True, force_failure_for_tests=True)

    run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message=HELLO,
        retrieved_candidates=[],
        style_examples=[{"previous_message": HELLO, "target_reply": HI_REPLY}],
        base_messages=[{"role": "system", "content": f"{SIMILAR_STYLE}:\n{USER_SAID}{HELLO}\n{PERSONA_REPLIED}{HI_REPLY}"}],
    )

    assert len(provider.calls) == 1
    assert SIMILAR_STYLE in str(provider.calls[0])
    assert HI_REPLY in str(provider.calls[0])
