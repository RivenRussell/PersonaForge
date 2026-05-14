import sqlite3

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from personaforge.db.sqlite import get_connection
from personaforge.services.wiki import (
    WikiRebuildResult,
    WikiSourceSummary,
    delete_wiki_entry,
    delete_wiki_source,
    ingest_wiki_source,
    list_wiki_sources,
    rebuild_wiki_entries,
    update_wiki_entry_status,
)


router = APIRouter(prefix="/api/wiki", tags=["wiki"])


class ManualWikiSourceRequest(BaseModel):
    source_type: str
    content: str
    filename: str | None = None


class WikiSourceResponse(BaseModel):
    source_id: str


class WikiEntriesResponse(BaseModel):
    entries: list[dict]


class WikiSourcesResponse(BaseModel):
    sources: list[WikiSourceSummary]


class WikiEntryStatusRequest(BaseModel):
    status: str


@router.post("/sources")
async def create_wiki_source(
    request: Request,
    source_type: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    connection: sqlite3.Connection = Depends(get_connection),
) -> WikiSourceResponse:
    persona_id = _get_single_persona_id(connection)
    try:
        if file is not None:
            content = await file.read()
            source_id = ingest_wiki_source(
                connection,
                persona_id=persona_id,
                source_type=source_type or "",
                filename=file.filename,
                content=content,
            )
        else:
            payload = await request.json()
            manual = ManualWikiSourceRequest.model_validate(payload)
            source_id = ingest_wiki_source(
                connection,
                persona_id=persona_id,
                source_type=manual.source_type,
                filename=manual.filename,
                content=manual.content,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid wiki source") from exc
    return WikiSourceResponse(source_id=source_id)


@router.get("/sources")
def list_wiki_sources_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> WikiSourcesResponse:
    persona_id = _get_single_persona_id(connection)
    return WikiSourcesResponse(sources=list_wiki_sources(connection, persona_id=persona_id))


@router.delete("/sources/{source_id}")
def delete_wiki_source_route(
    source_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    persona_id = _get_single_persona_id(connection)
    try:
        delete_wiki_source(connection, persona_id=persona_id, source_id=source_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Wiki source not found") from exc
    return {"ok": True}


@router.post("/rebuild")
def rebuild_wiki(
    connection: sqlite3.Connection = Depends(get_connection),
) -> WikiRebuildResult:
    persona_id = _get_single_persona_id(connection)
    try:
        return rebuild_wiki_entries(connection, persona_id=persona_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Wiki rebuild failed") from exc


@router.get("/entries")
def list_wiki_entries(
    connection: sqlite3.Connection = Depends(get_connection),
) -> WikiEntriesResponse:
    persona_id = _get_single_persona_id(connection)
    rows = connection.execute(
        """
        select id, entry_type, status, title, content
        from wiki_entry
        where persona_id = ?
        order by created_at, id
        """,
        (persona_id,),
    ).fetchall()
    entries = []
    for row in rows:
        sources = connection.execute(
            """
            select wiki_source_id, quote
            from wiki_entry_source
            where wiki_entry_id = ?
            order by wiki_source_id
            """,
            (row["id"],),
        ).fetchall()
        entries.append(
            {
                "id": row["id"],
                "entry_type": row["entry_type"],
                "status": row["status"],
                "title": row["title"],
                "content": row["content"],
                "sources": [
                    {
                        "source_table": "wiki_source",
                        "source_id": source["wiki_source_id"],
                        "quote": source["quote"],
                    }
                    for source in sources
                ],
            }
        )
    return WikiEntriesResponse(entries=entries)


@router.patch("/entries/{entry_id}")
def update_wiki_entry_status_route(
    entry_id: str,
    request: WikiEntryStatusRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    persona_id = _get_single_persona_id(connection)
    try:
        update_wiki_entry_status(
            connection,
            persona_id=persona_id,
            entry_id=entry_id,
            status=request.status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid wiki entry update") from exc
    return {"ok": True}


@router.delete("/entries/{entry_id}")
def delete_wiki_entry_route(
    entry_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    persona_id = _get_single_persona_id(connection)
    try:
        delete_wiki_entry(connection, persona_id=persona_id, entry_id=entry_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Wiki entry not found") from exc
    return {"ok": True}


def _get_single_persona_id(connection: sqlite3.Connection) -> str:
    row = connection.execute("select id from persona order by created_at limit 1").fetchone()
    if row is None:
        raise HTTPException(
            status_code=409,
            detail="Import chat data and select a target persona before using Wiki.",
        )
    return str(row["id"])
