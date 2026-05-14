import json

from personaforge.schemas.messages import StandardMessage


def export_messages_jsonl(messages: list[StandardMessage]) -> str:
    lines = [
        json.dumps(message.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))
        for message in messages
    ]
    return "\n".join(lines) + ("\n" if lines else "")
