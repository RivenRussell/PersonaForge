from datetime import UTC, datetime
from hashlib import sha256
import json
import sqlite3
from uuid import uuid4

from personaforge.schemas.knowledge import (
    KnowledgeSourceCreateRequest,
    KnowledgeSourceView,
)


def create_knowledge_source(
    connection: sqlite3.Connection,
    request: KnowledgeSourceCreateRequest,
) -> str:
    _ensure_persona_exists(connection, request.persona_id)
    if request.source_kind == "chat_import" and not request.linked_import_job_id:
        raise ValueError("chat import source requires linked_import_job_id")
    if request.source_kind != "chat_import" and not (request.content or "").strip():
        raise ValueError("content is required")

    content_text = _content_text(connection, request)
    source_id = f"wiki_source_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    metadata = {
        "filename": request.filename,
        "source_kind": request.source_kind,
        "visibility": request.visibility,
    }
    with connection:
        connection.execute(
            """
            insert into wiki_source(
                id, persona_id, source_type, source_kind, visibility, filename,
                content_text, content_hash, linked_import_job_id, metadata_json,
                created_at, deleted_at
            )
            values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, null)
            """,
            (
                source_id,
                request.persona_id,
                request.source_kind,
                request.source_kind,
                request.visibility,
                request.filename,
                content_text,
                _content_hash(content_text),
                request.linked_import_job_id,
                json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
                now,
            ),
        )
    return source_id


def list_knowledge_sources(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
) -> list[KnowledgeSourceView]:
    _ensure_persona_exists(connection, persona_id)
    rows = connection.execute(
        """
        select
            source.id,
            source.persona_id,
            coalesce(source.source_kind, source.source_type) as source_kind,
            source.visibility,
            source.filename,
            source.created_at,
            source.linked_import_job_id,
            count(claim.id) as claim_count
        from wiki_source source
        left join wiki_claim claim on claim.source_id = source.id
        where source.persona_id = ? and source.deleted_at is null
        group by source.id
        order by source.created_at, source.id
        """,
        (persona_id,),
    ).fetchall()
    return [
        KnowledgeSourceView(
            id=str(row["id"]),
            persona_id=str(row["persona_id"]),
            source_kind=str(row["source_kind"]),
            visibility=row["visibility"],
            filename=None if row["filename"] is None else str(row["filename"]),
            created_at=str(row["created_at"]),
            claim_count=int(row["claim_count"]),
            linked_import_job_id=None
            if row["linked_import_job_id"] is None
            else str(row["linked_import_job_id"]),
        )
        for row in rows
    ]


def delete_knowledge_source(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    source_id: str,
) -> None:
    _ensure_persona_exists(connection, persona_id)
    now = datetime.now(tz=UTC).isoformat()
    with connection:
        cursor = connection.execute(
            """
            update wiki_source
            set deleted_at = ?
            where id = ? and persona_id = ? and deleted_at is null
            """,
            (now, source_id, persona_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("knowledge source not found")
        connection.execute(
            "delete from wiki_claim where source_id = ? and persona_id = ?",
            (source_id, persona_id),
        )


def _content_text(
    connection: sqlite3.Connection,
    request: KnowledgeSourceCreateRequest,
) -> str:
    if request.source_kind != "chat_import":
        return (request.content or "").strip()
    row = connection.execute(
        """
        select preview_json
        from import_job
        where id = ? and persona_id = ?
        """,
        (request.linked_import_job_id, request.persona_id),
    ).fetchone()
    if row is None:
        raise ValueError("linked import job not found")
    return row["preview_json"] or ""


def _ensure_persona_exists(connection: sqlite3.Connection, persona_id: str) -> None:
    row = connection.execute("select 1 from persona where id = ?", (persona_id,)).fetchone()
    if row is None:
        raise ValueError("persona not found")


def _content_hash(content_text: str) -> str:
    return sha256(content_text.encode("utf-8")).hexdigest()
