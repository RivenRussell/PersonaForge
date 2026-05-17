from personaforge.api.client_redaction import redact_payload_for_logs


def test_api_keys_prompts_paths_and_full_chat_logs_are_redacted() -> None:
    payload = {
        "api_key": "sk-secret",
        "prompt": "FULL PROMPT SHOULD NOT LOG",
        "path": "G:\\Code\\PersonaForge\\data\\personaforge.sqlite3",
        "messages": ["complete chat text"],
        "nested": {"embedding_api_key": "sk-embedding-secret", "content_text": "full source body"},
    }

    redacted = redact_payload_for_logs(payload)

    assert "sk-secret" not in redacted
    assert "sk-embedding-secret" not in redacted
    assert "FULL PROMPT SHOULD NOT LOG" not in redacted
    assert "G:\\Code" not in redacted
    assert "complete chat text" not in redacted
    assert "full source body" not in redacted
