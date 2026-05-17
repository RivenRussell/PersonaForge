from datetime import UTC, datetime
import json
import sqlite3
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.normalization import normalize_messages


class ImportCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload: dict[str, Any] | list[Any]
    target_sender_id: str
    persona_display_name: str
    authorization_note: str
    authorization_granted_by: str = "local-user"
    source_label: str = "wx-cli"


class ImportCommitResult(BaseModel):
    persona_id: str
    import_job_id: str
    inserted_messages: int
    skipped_duplicates: int
    status: Literal["completed", "failed"]
    style_status: str | None = None
    style_examples_created: int = 0
    retrieval_indexed_count: int | None = None
    retrieval_embedding_model: str | None = None
    post_commit_warning: str | None = None


def commit_import(
    connection: sqlite3.Connection, request: ImportCommitRequest
) -> ImportCommitResult:
    if not request.target_sender_id.strip():
        raise ValueError("target_sender_id is required")

    now = _now()
    persona_id = _get_or_create_persona(connection, request, now)
    import_job_id = _new_id("import")

    connection.execute(
        """
        insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at)
        values(?, ?, ?, 'pending', ?, 0, ?)
        """,
        (import_job_id, persona_id, request.source_label, request.target_sender_id, now),
    )
    connection.execute(
        """
        insert into authorization(id, persona_id, granted_by, note, source_label, created_at)
        values(?, ?, ?, ?, ?, ?)
        """,
        (
            _new_id("auth"),
            persona_id,
            request.authorization_granted_by,
            request.authorization_note,
            request.source_label,
            now,
        ),
    )
    connection.commit()

    try:
        records = parse_wx_cli_json(request.payload)
        messages = normalize_messages(records, target_sender_id=request.target_sender_id)
    except ValueError as exc:
        connection.execute(
            "update import_job set status = 'failed', message_count = 0 where id = ?",
            (import_job_id,),
        )
        connection.commit()
        raise ValueError("import payload could not be committed") from exc

    inserted = 0
    skipped = 0
    try:
        for message in messages:
            cursor = connection.execute(
                """
                insert or ignore into message(
                    id,
                    import_job_id,
                    persona_id,
                    source,
                    conversation_id,
                    message_id,
                    timestamp,
                    sender_id,
                    sender_name,
                    is_target,
                    chat_type,
                    content,
                    message_type,
                    raw_json
                )
                values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _new_id("msg"),
                    import_job_id,
                    persona_id,
                    message.source,
                    message.conversation_id,
                    message.message_id,
                    message.timestamp.isoformat() if message.timestamp is not None else None,
                    message.sender_id,
                    message.sender_name,
                    1 if message.is_target else 0,
                    message.chat_type,
                    message.content,
                    message.message_type,
                    json.dumps(message.raw, ensure_ascii=False, separators=(",", ":")),
                ),
            )
            if cursor.rowcount == 1:
                inserted += 1
            else:
                skipped += 1

        connection.execute(
            "update import_job set status = 'completed', message_count = ? where id = ?",
            (inserted, import_job_id),
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        connection.execute(
            "update import_job set status = 'failed', message_count = 0 where id = ?",
            (import_job_id,),
        )
        connection.commit()
        raise

    return ImportCommitResult(
        persona_id=persona_id,
        import_job_id=import_job_id,
        inserted_messages=inserted,
        skipped_duplicates=skipped,
        status="completed",
    )


def _get_or_create_persona(
    connection: sqlite3.Connection, request: ImportCommitRequest, now: str
) -> str:
    row = connection.execute("select id from persona limit 1").fetchone()
    if row is not None:
        persona_id = row["id"] if isinstance(row, sqlite3.Row) else row[0]
        connection.execute(
            """
            update persona
            set display_name = ?, target_sender_id = ?, updated_at = ?
            where id = ?
            """,
            (request.persona_display_name, request.target_sender_id, now, persona_id),
        )
        return str(persona_id)

    persona_id = _new_id("persona")
    connection.execute(
        """
        insert into persona(id, display_name, target_sender_id, created_at, updated_at)
        values(?, ?, ?, ?, ?)
        """,
        (persona_id, request.persona_display_name, request.target_sender_id, now, now),
    )
    return persona_id


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _now() -> str:
    return datetime.now(tz=UTC).isoformat()
