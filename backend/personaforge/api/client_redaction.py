import json
import re
from typing import Any


SENSITIVE_KEYS = {"api_key", "embedding_api_key", "prompt", "messages", "content_text"}


def redact_payload_for_logs(payload: Any) -> str:
    redacted = _redact(payload)
    text = json.dumps(redacted, ensure_ascii=False, sort_keys=True)
    text = re.sub(r"[A-Za-z]:\\[^\"\s]+", "[path]", text)
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "[api-key]", text)
    return text


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[redacted]" if str(key) in SENSITIVE_KEYS else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return ["[redacted-list]" if item and isinstance(item, str) else _redact(item) for item in value]
    if isinstance(value, str) and value.startswith("sk-"):
        return "[api-key]"
    return value
