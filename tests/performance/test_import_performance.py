from time import perf_counter

import pytest

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.import_preview import build_import_preview
from personaforge.services.normalization import normalize_messages


@pytest.mark.performance
def test_import_preview_and_normalization_10k_rows_under_5_seconds() -> None:
    payload = {
        "conversation_id": "chat-1",
        "chat_type": "private",
        "messages": [
            {
                "message_id": str(index),
                "timestamp": 1_700_000_000 + index,
                "sender_id": "alice" if index % 2 == 0 else "bob",
                "sender_name": "Alice" if index % 2 == 0 else "Bob",
                "content": f"message {index}",
                "message_type": "text",
            }
            for index in range(10_000)
        ],
    }

    started = perf_counter()
    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)
    messages = normalize_messages(records, target_sender_id="alice")
    elapsed = perf_counter() - started

    print(f"import_preview_normalization_seconds={elapsed:.4f}")
    assert preview.total_messages == 10_000
    assert len(messages) == 10_000
    assert elapsed < 5.0
