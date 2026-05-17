from datetime import UTC, datetime
from pathlib import Path
import json
import sqlite3
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.schemas.imports import ImportPreview
from personaforge.services.import_commit import ImportCommitResult
from personaforge.services.import_preview import build_import_preview
from personaforge.services.normalization import normalize_messages


IMPORT_STAGING_DIR = Path("data/import_staging")


class ImportJobCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_label: str = "wx-cli"
    payload: dict[str, Any] | list[Any]


class ImportJobCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    persona_id: str
    target_sender_id: str
    authorization_note: str
    authorization_granted_by: str = "local-user"


class ImportJobCreateResponse(BaseModel):
    job_id: str


class ImportJobStatus(BaseModel):
    job_id: str
    persona_id: str | None
    source: str
    status: Literal[
        "pending",
        "previewing",
        "preview_ready",
        "committing",
        "completed",
        "failed",
        "cancelled",
    ]
    target_sender_id: str | None = None
    message_count: int
    progress_current: int
    progress_total: int
    error_summary: str | None = None
    preview: ImportPreview | None = None
    created_at: str
    updated_at: str | None = None


def create_import_job(
    connection: sqlite3.Connection,
    request: ImportJobCreateRequest,
    *,
    staging_dir: Path = IMPORT_STAGING_DIR,
) -> str:
    job_id = _new_id("import")
    now = _now()
    staging_path = _write_staging_payload(job_id, request.payload, staging_dir)
    with connection:
        connection.execute(
            """
            insert into import_job(
                id, persona_id, source, status, target_sender_id, message_count,
                progress_current, progress_total, error_summary, staging_path,
                preview_json, created_at, updated_at
            )
            values(?, null, ?, 'previewing', null, 0, 0, 0, null, ?, null, ?, ?)
            """,
            (job_id, request.source_label, str(staging_path), now, now),
        )

    try:
        records = parse_wx_cli_json(request.payload)
        preview = build_import_preview(records)
        preview_json = preview.model_dump_json()
        with connection:
            connection.execute(
                """
                update import_job
                set status = 'preview_ready',
                    message_count = ?,
                    progress_current = ?,
                    progress_total = ?,
                    preview_json = ?,
                    updated_at = ?
                where id = ?
                """,
                (preview.total_messages, preview.total_messages, preview.total_messages, preview_json, _now(), job_id),
            )
    except ValueError as exc:
        with connection:
            connection.execute(
                """
                update import_job
                set status = 'failed', error_summary = ?, updated_at = ?
                where id = ?
                """,
                (str(exc), _now(), job_id),
            )
        raise ValueError(str(exc)) from exc
    return job_id


def get_import_job(connection: sqlite3.Connection, job_id: str) -> ImportJobStatus | None:
    row = connection.execute(
        """
        select
            id, persona_id, source, status, target_sender_id, message_count,
            progress_current, progress_total, error_summary, preview_json,
            created_at, updated_at
        from import_job
        where id = ?
        """,
        (job_id,),
    ).fetchone()
    if row is None:
        return None
    preview = None
    if row["preview_json"]:
        preview = ImportPreview.model_validate_json(row["preview_json"])
    return ImportJobStatus(
        job_id=str(row["id"]),
        persona_id=None if row["persona_id"] is None else str(row["persona_id"]),
        source=str(row["source"]),
        status=row["status"],
        target_sender_id=None if row["target_sender_id"] is None else str(row["target_sender_id"]),
        message_count=int(row["message_count"] or 0),
        progress_current=int(row["progress_current"] or 0),
        progress_total=int(row["progress_total"] or 0),
        error_summary=None if row["error_summary"] is None else str(row["error_summary"]),
        preview=preview,
        created_at=str(row["created_at"]),
        updated_at=None if row["updated_at"] is None else str(row["updated_at"]),
    )


def commit_import_job(
    connection: sqlite3.Connection,
    job_id: str,
    request: ImportJobCommitRequest,
    *,
    staging_dir: Path = IMPORT_STAGING_DIR,
) -> ImportCommitResult:
    job = connection.execute(
        "select id, source, staging_path, status from import_job where id = ?",
        (job_id,),
    ).fetchone()
    if job is None:
        raise ValueError("import job not found")
    if job["status"] not in {"preview_ready", "completed", "failed"}:
        raise ValueError("import job is not ready to commit")

    _ensure_persona_exists(connection, request.persona_id)
    payload = _read_staging_payload(str(job["staging_path"]), staging_dir)
    records = parse_wx_cli_json(payload)
    messages = normalize_messages(records, target_sender_id=request.target_sender_id)
    now = _now()
    inserted = 0
    skipped = 0
    with connection:
        connection.execute(
            """
            update import_job
            set persona_id = ?, status = 'committing', target_sender_id = ?,
                progress_current = 0, progress_total = ?, updated_at = ?
            where id = ?
            """,
            (request.persona_id, request.target_sender_id, len(messages), now, job_id),
        )
        connection.execute(
            """
            insert into authorization(id, persona_id, granted_by, note, source_label, created_at)
            values(?, ?, ?, ?, ?, ?)
            """,
            (
                _new_id("auth"),
                request.persona_id,
                request.authorization_granted_by,
                request.authorization_note,
                str(job["source"]),
                now,
            ),
        )
        _add_persona_aliases(connection, request.persona_id, request.target_sender_id, records, str(job["source"]), now)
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
                    job_id,
                    request.persona_id,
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
            """
            update import_job
            set status = 'completed', message_count = ?,
                progress_current = ?, progress_total = ?, updated_at = ?
            where id = ?
            """,
            (inserted, len(messages), len(messages), _now(), job_id),
        )
    return ImportCommitResult(
        persona_id=request.persona_id,
        import_job_id=job_id,
        inserted_messages=inserted,
        skipped_duplicates=skipped,
        status="completed",
    )


def _write_staging_payload(job_id: str, payload: dict[str, Any] | list[Any], staging_dir: Path) -> Path:
    root = staging_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = (root / f"{job_id}.json").resolve()
    path.relative_to(root)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def _read_staging_payload(staging_path: str, staging_dir: Path) -> dict[str, Any] | list[Any]:
    root = staging_dir.resolve()
    path = Path(staging_path).resolve()
    path.relative_to(root)
    return json.loads(path.read_text(encoding="utf-8"))


def _ensure_persona_exists(connection: sqlite3.Connection, persona_id: str) -> None:
    row = connection.execute("select 1 from persona where id = ?", (persona_id,)).fetchone()
    if row is None:
        raise ValueError("persona not found")


def _add_persona_aliases(
    connection: sqlite3.Connection,
    persona_id: str,
    target_sender_id: str,
    records: list[Any],
    source_label: str,
    now: str,
) -> None:
    aliases = {("sender_id", target_sender_id), ("source", source_label)}
    for record in records:
        if record.sender_id == target_sender_id and record.sender_name:
            aliases.add(("sender_name", record.sender_name))
    for alias_type, alias_value in aliases:
        if not alias_value:
            continue
        connection.execute(
            """
            insert or ignore into persona_alias(id, persona_id, alias_type, alias_value, source_label, created_at)
            values(?, ?, ?, ?, ?, ?)
            """,
            (_new_id("alias"), persona_id, alias_type, alias_value, source_label, now),
        )


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _now() -> str:
    return datetime.now(tz=UTC).isoformat()
