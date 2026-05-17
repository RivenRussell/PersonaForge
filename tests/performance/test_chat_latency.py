import time

import pytest

from personaforge.services.chat import assemble_chat_context


@pytest.mark.performance
def test_chat_context_assembly_stays_under_local_budget() -> None:
    started = time.perf_counter()

    context = assemble_chat_context(
        persona_name="Alice",
        user_message="hello",
        wiki_claims=[],
        style_examples=[],
        recent_messages=[],
        context_mode="privacy",
    )

    elapsed_ms = (time.perf_counter() - started) * 1000
    assert context.user_message == "hello"
    assert elapsed_ms < 250
