from typing import Any

from pydantic import ValidationError

from personaforge.schemas.imports import WxCliRecord


def parse_wx_cli_json(payload: Any) -> list[WxCliRecord]:
    if isinstance(payload, list):
        messages = payload
        conversation_id = None
        chat_type = "unknown"
    elif isinstance(payload, dict) and isinstance(payload.get("messages"), list):
        messages = payload["messages"]
        conversation_id = _conversation_id(payload)
        chat_type = payload.get("chat_type", "unknown")
    else:
        raise ValueError("wx-cli payload must be a list or an object with a messages list")

    records: list[WxCliRecord] = []
    for item in messages:
        if not isinstance(item, dict):
            raise ValueError("wx-cli messages must be objects")
        data = dict(item)
        _apply_actual_export_aliases(data, payload if isinstance(payload, dict) else {})
        data.setdefault("conversation_id", conversation_id)
        data.setdefault("chat_type", chat_type)
        data["raw"] = dict(item)
        try:
            records.append(WxCliRecord.model_validate(data))
        except ValidationError as exc:
            raise ValueError("wx-cli message is missing required fields") from exc
    return records


def _conversation_id(payload: dict[str, Any]) -> str | None:
    conversation_id = payload.get("conversation_id")
    if conversation_id:
        return str(conversation_id)
    username = payload.get("username")
    if username:
        return str(username)
    chat = payload.get("chat")
    if isinstance(chat, dict) and chat.get("name"):
        return str(chat["name"])
    if isinstance(chat, str) and chat:
        return chat
    return None


def _apply_actual_export_aliases(data: dict[str, Any], payload: dict[str, Any]) -> None:
    if data.get("message_id") is None and data.get("local_id") is not None:
        data["message_id"] = str(data["local_id"])
    if data.get("sender_id") is None and data.get("sender") is not None:
        data["sender_id"] = _sender_id_from_export(data["sender"], payload)
    if data.get("sender_name") is None and data.get("sender") is not None:
        data["sender_name"] = _sender_name_from_export(data["sender"], payload)
    if data.get("message_type") is None and data.get("type") is not None:
        data["message_type"] = _message_type_from_export_type(data["type"])


def _sender_id_from_export(value: Any, payload: dict[str, Any]) -> str:
    sender = str(value)
    if sender:
        return sender
    username = payload.get("username")
    return str(username) if username else "unknown"


def _sender_name_from_export(value: Any, payload: dict[str, Any]) -> str:
    sender = str(value)
    if sender:
        return sender
    chat = payload.get("chat")
    if isinstance(chat, dict) and chat.get("name"):
        return str(chat["name"])
    if isinstance(chat, str) and chat:
        return chat
    username = payload.get("username")
    return str(username) if username else "unknown"


def _message_type_from_export_type(value: Any) -> str:
    normalized = str(value).lower()
    if normalized in {"text", "txt", "message", "1", "文本"}:
        return "text"
    if normalized in {"image", "img", "picture", "3", "图片"}:
        return "image"
    if normalized in {"voice", "audio", "34", "通话"}:
        return "voice"
    if normalized in {"file", "attachment", "49", "链接/文件", "视频"}:
        return "file"
    if normalized in {"system", "sys", "10000", "系统"}:
        return "system"
    return "unknown"
