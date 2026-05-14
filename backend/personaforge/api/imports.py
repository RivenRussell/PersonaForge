from typing import Any

import json
import sqlite3

from fastapi import APIRouter, Body, Depends, HTTPException, Response

from personaforge.db.sqlite import get_connection
from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.schemas.imports import ImportPreview
from personaforge.schemas.messages import StandardMessage
from personaforge.services.import_commit import (
    ImportCommitRequest,
    ImportCommitResult,
    commit_import,
)
from personaforge.services.import_preview import build_import_preview
from personaforge.services.jsonl import export_messages_jsonl


router = APIRouter(prefix="/api/imports", tags=["imports"])


@router.post("/preview")
def preview_import(payload: Any = Body(...)) -> ImportPreview:
    try:
        records = parse_wx_cli_json(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid wx-cli import payload") from exc
    return build_import_preview(records)


@router.post("/commit")
def commit_import_route(
    request: ImportCommitRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ImportCommitResult:
    try:
        return commit_import(connection, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid import commit request") from exc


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
