from typing import Any

import json
import sqlite3

from fastapi import APIRouter, Body, Depends, HTTPException, Response

from personaforge.db.sqlite import get_connection
from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.schemas.imports import ImportPreview
from personaforge.schemas.messages import StandardMessage
from personaforge.services.import_jobs import (
    ImportJobCommitRequest,
    ImportJobCreateRequest,
    ImportJobCreateResponse,
    ImportJobStatus,
    commit_import_job,
    create_import_job,
    get_import_job,
)
from personaforge.services.import_commit import (
    ImportCommitRequest,
    ImportCommitResult,
    commit_import,
)
from personaforge.services.import_preview import build_import_preview
from personaforge.services.jsonl import export_messages_jsonl
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index
from personaforge.services.style import rebuild_style_profile


router = APIRouter(prefix="/api/imports", tags=["imports"])
job_router = APIRouter(prefix="/api/import-jobs", tags=["import-jobs"])


@router.post("/preview")
def preview_import(payload: Any = Body(...)) -> ImportPreview:
    try:
        records = parse_wx_cli_json(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return build_import_preview(records)


@router.post("/commit")
def commit_import_route(
    request: ImportCommitRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ImportCommitResult:
    try:
        return commit_import(connection, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{import_job_id}/messages.jsonl")
def export_import_messages_jsonl(
    import_job_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> Response:
    rows = connection.execute(
        """
        select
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
        from message
        where import_job_id = ?
        order by rowid
        """,
        (import_job_id,),
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="Import job messages not found")

    messages = [
        StandardMessage(
            source=row["source"],
            conversation_id=row["conversation_id"],
            message_id=row["message_id"],
            timestamp=row["timestamp"],
            sender_id=row["sender_id"],
            sender_name=row["sender_name"],
            is_target=bool(row["is_target"]),
            chat_type=row["chat_type"],
            content=row["content"],
            message_type=row["message_type"],
            raw=json.loads(row["raw_json"]),
        )
        for row in rows
    ]
    return Response(content=export_messages_jsonl(messages), media_type="application/x-ndjson")


@job_router.post("")
def create_import_job_route(
    request: ImportJobCreateRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ImportJobCreateResponse:
    try:
        job_id = create_import_job(connection, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ImportJobCreateResponse(job_id=job_id)


@job_router.get("/{job_id}")
def get_import_job_route(
    job_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ImportJobStatus:
    job = get_import_job(connection, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Import job not found")
    return job


@job_router.post("/{job_id}/commit")
def commit_import_job_route(
    job_id: str,
    request: ImportJobCommitRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ImportCommitResult:
    try:
        result = commit_import_job(connection, job_id, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _with_post_commit_refresh(connection, result)


@job_router.get("/{job_id}/messages.jsonl")
def export_import_job_messages_jsonl(
    job_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> Response:
    return export_import_messages_jsonl(job_id, connection)


def _with_post_commit_refresh(
    connection: sqlite3.Connection,
    result: ImportCommitResult,
) -> ImportCommitResult:
    warning_parts: list[str] = []
    style_status: str | None = None
    style_examples_created = 0
    indexed_count: int | None = None
    embedding_model: str | None = None
    try:
        style_result = rebuild_style_profile(connection, persona_id=result.persona_id)
        style_status = style_result.status
        style_examples_created = _style_example_count(connection, result.persona_id)
    except Exception as exc:  # pragma: no cover - defensive so imports stay committed.
        warning_parts.append(f"style rebuild failed: {exc}")

    try:
        provider = _active_local_embedding_provider(connection)
        if provider is None:
            warning_parts.append("retrieval index was not rebuilt because no active provider is configured")
        else:
            rebuild_result = rebuild_vector_index(
                connection,
                persona_id=result.persona_id,
                embedding_provider=provider,
            )
            indexed_count = rebuild_result.indexed_count
            embedding_model = rebuild_result.embedding_model
    except Exception as exc:  # pragma: no cover - defensive so imports stay committed.
        warning_parts.append(f"retrieval rebuild failed: {exc}")

    return result.model_copy(
        update={
            "style_status": style_status,
            "style_examples_created": style_examples_created,
            "retrieval_indexed_count": indexed_count,
            "retrieval_embedding_model": embedding_model,
            "post_commit_warning": "; ".join(warning_parts) if warning_parts else None,
        }
    )


def _style_example_count(connection: sqlite3.Connection, persona_id: str) -> int:
    row = connection.execute(
        "select count(*) as count from style_example where persona_id = ?",
        (persona_id,),
    ).fetchone()
    return int(row["count"] if row is not None else 0)


def _active_local_embedding_provider(connection: sqlite3.Connection) -> HashingEmbeddingProvider | None:
    row = connection.execute(
        """
        select embedding_provider_type, embedding_model
        from model_provider
        where is_active = 1
        limit 1
        """
    ).fetchone()
    if row is None:
        return None
    if row["embedding_provider_type"] != "local":
        return None
    return HashingEmbeddingProvider(model=str(row["embedding_model"]))
