from collections import Counter
import re
from datetime import UTC, datetime
import json
import sqlite3
from uuid import uuid4

from personaforge.schemas.style import StyleProfileResult


def rebuild_style_profile(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    min_messages: int = 3,
) -> StyleProfileResult:
    rows = connection.execute(
        """
        select id, message_id, content
        from message
        where persona_id = ? and is_target = 1 and message_type = 'text'
        order by rowid
        """,
        (persona_id,),
    ).fetchall()
    connection.execute("delete from style_example where persona_id = ?", (persona_id,))

    if len(rows) < min_messages:
        result = StyleProfileResult(status="insufficient_data", message_count=len(rows))
        _replace_profile(connection, persona_id, result)
        connection.commit()
        return result

    style_rows = [
        (row, content)
        for row in rows
        if (content := _clean_style_content(str(row["content"])))
    ]
    if len(style_rows) < min_messages:
        result = StyleProfileResult(status="insufficient_data", message_count=len(style_rows))
        _replace_profile(connection, persona_id, result)
        connection.commit()
        return result

    contents = [content for _, content in style_rows]
    lengths = [len(content) for content in contents]
    punctuation = _count_punctuation(contents)
    common_endings = _common_endings(contents)
    common_expressions = _common_expressions(contents)
    repeated = [phrase for phrase, count in Counter(contents).most_common() if count > 1][:10]
    refusal_examples = [content for content in contents if _looks_like_refusal(content)][:10]
    result = StyleProfileResult(
        status="ready",
        message_count=len(style_rows),
        average_length=round(sum(lengths) / len(lengths), 1),
        short_reply_ratio=sum(1 for length in lengths if length <= 10) / len(lengths),
        punctuation=punctuation,
        common_endings=common_endings,
        common_expressions=common_expressions,
        top_repeated_phrases=repeated,
        refusal_examples=refusal_examples,
    )
    _replace_profile(connection, persona_id, result)
    now = datetime.now(tz=UTC).isoformat()
    for row, content in style_rows[:20]:
        connection.execute(
            """
            insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
            values(?, ?, ?, ?, ?, ?)
            """,
            (
                f"style_example_{uuid4().hex}",
                persona_id,
                row["message_id"],
                content,
                json.dumps({"source_message_id": row["id"]}, separators=(",", ":")),
                now,
            ),
        )
    connection.commit()
    return result


def _normalize_content(content: str) -> str:
    return content.strip().replace("\r\n", "\n")


def _clean_style_content(content: str) -> str:
    lines = []
    for line in _normalize_content(content).split("\n"):
        stripped = line.strip()
        if not stripped or _looks_like_system_text(stripped):
            continue
        lines.append(stripped)
    return "\n".join(lines)


def _count_punctuation(contents: list[str]) -> dict[str, int]:
    marks = ("!", "?", ".", "~", ",", "。", "？", "！", "～", "…", "，")
    counts = {mark: sum(content.count(mark) for content in contents) for mark in marks}
    return {mark: count for mark, count in counts.items() if count > 0}


def _common_endings(contents: list[str]) -> list[str]:
    endings = [
        content[-1]
        for content in contents
        if content and not _looks_like_system_text(content)
    ]
    counts = Counter(endings)
    return [ending for ending, count in counts.most_common() if count > 1][:5]


def _common_expressions(contents: list[str]) -> list[str]:
    expressions: list[str] = []
    for content in contents:
        if _looks_like_system_text(content):
            continue
        if len(content) <= 2:
            expressions.append(content)
            continue
        if _contains_repeated_characters(content):
            expressions.append(content)
            continue
        if any(marker in content for marker in ("哈", "啦", "呀", "欸", "嗯", "哦", "～", "!", "！", "？", "?", "。")):
            expressions.append(content)
    return _unique_limit(expressions, 10)


def _looks_like_refusal(content: str) -> bool:
    lowered = content.lower()
    return any(
        marker in lowered
        for marker in (
            "not",
            "cannot",
            "can't",
            "unable",
            "refuse",
            "不行",
            "没空",
            "没法",
            "不能",
            "不要",
            "不方便",
            "改天",
            "下次",
            "算了",
            "抱歉",
        )
    )


def _looks_like_system_text(content: str) -> bool:
    stripped = content.strip()
    return stripped.startswith("[") or stripped.startswith("{") or stripped.startswith("<")


def _contains_repeated_characters(content: str) -> bool:
    return bool(re.search(r"(.)\1{2,}", content))


def _unique_limit(values: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
        if len(result) >= limit:
            break
    return result


def _replace_profile(
    connection: sqlite3.Connection,
    persona_id: str,
    result: StyleProfileResult,
) -> None:
    now = datetime.now(tz=UTC).isoformat()
    connection.execute("delete from style_profile where persona_id = ?", (persona_id,))
    connection.execute(
        """
        insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at)
        values(?, ?, ?, ?, ?, ?)
        """,
        (
            f"style_profile_{uuid4().hex}",
            persona_id,
            result.status,
            result.model_dump_json(),
            now,
            now,
        ),
    )
