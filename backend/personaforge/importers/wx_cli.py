from typing import Any

from pydantic import ValidationError

from personaforge.schemas.imports import WxCliRecord

_MESSAGE_COLLECTION_KEYS = ("messages", "records", "items", "data", "chat_records", "message_list")


def parse_wx_cli_json(payload: Any) -> list[WxCliRecord]:
    messages, root_payload, conversation_id, chat_type = _resolve_messages(payload)

    records: list[WxCliRecord] = []
    for item in messages:
        if not isinstance(item, dict):
            raise ValueError("wx-cli messages must be objects")

        data = dict(item)
        if isinstance(root_payload, dict):
            _apply_actual_export_aliases(data, root_payload)
            _apply_common_export_aliases(data, root_payload)
        else:
            _apply_common_export_aliases(data, {})
        data.setdefault("conversation_id", conversation_id)
        data.setdefault("chat_type", chat_type)
        data["raw"] = dict(item)
        try:
            records.append(WxCliRecord.model_validate(data))
        except ValidationError as exc:
            raise ValueError("wx-cli message is missing required fields") from exc
    return records


def _resolve_messages(payload: Any) -> tuple[list[Any], dict[str, Any], str | None, str]:
    if isinstance(payload, list):
        return payload, {}, None, "unknown"
    if not isinstance(payload, dict):
        raise ValueError("wx-cli payload must be a list or an object with a messages list")

    for key in _MESSAGE_COLLECTION_KEYS:
        value = payload.get(key)
        if isinstance(value, list):
            return value, payload, _conversation_id(payload), str(payload.get("chat_type", "unknown"))
    raise ValueError("wx-cli payload must be a list or an object with a messages list")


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


def _apply_common_export_aliases(data: dict[str, Any], payload: dict[str, Any]) -> None:
    _set_first_present(data, "message_id", ("message_id", "msg_id", "msgid", "msgId", "id", "mid"))
    if data.get("sender_id") is None:
        for key in ("sender_id", "talker", "from_user", "fromUser", "sender", "from", "user_id", "wxid"):
            value = data.get(key)
            if value not in (None, ""):
                data["sender_id"] = str(value)
                break
        if data.get("sender_id") is None:
            data["sender_id"] = _sender_id_from_export(data.get("sender"), payload)
    if data.get("sender_name") is None:
        for key in ("sender_name", "senderName", "nick_name", "nickname", "display_name", "displayName", "name"):
            value = data.get(key)
            if value not in (None, ""):
                data["sender_name"] = str(value)
                break
        if data.get("sender_name") is None and data.get("sender") is not None:
            data["sender_name"] = _sender_name_from_export(data["sender"], payload)
    _set_first_present(
        data,
        "content",
        ("content", "text", "str_content", "strContent", "message", "body", "msg"),
    )
    _set_first_present(
        data,
        "message_type",
        ("message_type", "msg_type", "msgType", "type", "type_name", "typeName"),
    )
    _set_first_present(
        data,
        "timestamp",
        ("timestamp", "create_time", "createTime", "time", "send_time", "sendTime", "datetime"),
    )


def _set_first_present(data: dict[str, Any], target_key: str, candidate_keys: tuple[str, ...]) -> None:
    if data.get(target_key) is not None:
        return
    for key in candidate_keys:
        value = data.get(key)
        if value is not None:
            data[target_key] = value
            return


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
