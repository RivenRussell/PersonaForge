import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from personaforge.db.sqlite import get_connection
from personaforge.services.embeddings import OpenAICompatibleEmbeddingProvider
from personaforge.services.retrieval import (
    EmbeddingProvider,
    HashingEmbeddingProvider,
    VectorRebuildResult,
    rebuild_vector_index,
)


router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


class RetrievalStatusResponse(BaseModel):
    needs_rebuild: bool
    embedding_model: str | None = None
    message: str | None = None


@router.post("/rebuild")
def rebuild_retrieval_route(
    persona_id: str | None = None,
    connection: sqlite3.Connection = Depends(get_connection),
) -> VectorRebuildResult:
    resolved_persona_id = _get_single_persona_id(connection, persona_id)
    provider = _get_active_embedding_provider(connection)
    return rebuild_vector_index(connection, persona_id=resolved_persona_id, embedding_provider=provider)


@router.get("/status")
def retrieval_status_route(
    persona_id: str | None = None,
    connection: sqlite3.Connection = Depends(get_connection),
) -> RetrievalStatusResponse:
    try:
        resolved_persona_id = _get_single_persona_id(connection, persona_id)
        provider = _get_active_embedding_provider(connection)
    except HTTPException as exc:
        if exc.status_code == 409:
            return RetrievalStatusResponse(needs_rebuild=True, message=exc.detail)
        raise
    row = connection.execute(
        """
        select embedding_model
        from vector_index_item
        where persona_id = ? and deleted_at is null
        limit 1
        """,
        (resolved_persona_id,),
    ).fetchone()
    if row is None:
        return RetrievalStatusResponse(needs_rebuild=True, embedding_model=provider.model)
    if _has_missing_index_sources(connection, resolved_persona_id):
        return RetrievalStatusResponse(
            needs_rebuild=True,
            embedding_model=row["embedding_model"],
            message="Rebuild retrieval before chatting with this provider.",
        )
    return RetrievalStatusResponse(
        needs_rebuild=row["embedding_model"] != provider.model,
        embedding_model=row["embedding_model"],
    )


def _get_single_persona_id(connection: sqlite3.Connection, persona_id: str | None) -> str:
    if persona_id is not None:
        row = connection.execute("select id from persona where id = ?", (persona_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Persona not found.")
        return str(row["id"])

    rows = connection.execute(
        "select id from persona order by created_at, id limit 2"
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=409, detail="Import a persona before rebuilding retrieval.")
    if len(rows) > 1:
        raise HTTPException(status_code=409, detail="存在多个人物画像，请提供 persona_id。")
    return str(rows[0]["id"])


def _get_active_embedding_provider(connection: sqlite3.Connection) -> EmbeddingProvider:
    row = connection.execute(
        """
        select embedding_provider_type, embedding_base_url, embedding_api_key, embedding_model, timeout_seconds
        from model_provider
        where is_active = 1
        limit 1
        """
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=409, detail="Configure an active model provider first.")
    if row["embedding_provider_type"] == "cloud":
        if not row["embedding_base_url"] or not row["embedding_api_key"]:
            raise HTTPException(status_code=409, detail="Configure a cloud embedding provider first.")
        return OpenAICompatibleEmbeddingProvider(
            base_url=row["embedding_base_url"],
            api_key=row["embedding_api_key"],
            model=row["embedding_model"],
            timeout_seconds=row["timeout_seconds"],
        )
    return HashingEmbeddingProvider(model=row["embedding_model"])


def _has_missing_index_sources(connection: sqlite3.Connection, persona_id: str) -> bool:
    missing_wiki = connection.execute(
        """
        select 1
        from vector_index_item v
        left join wiki_entry w on w.id = v.source_id
        where v.persona_id = ?
          and v.deleted_at is null
          and v.source_table = 'wiki_entry'
          and w.id is null
        limit 1
        """,
        (persona_id,),
    ).fetchone()
    if missing_wiki is not None:
        return True
    missing_claim = connection.execute(
        """
        select 1
        from vector_index_item v
        left join wiki_claim c on c.id = v.source_id
        where v.persona_id = ?
          and v.deleted_at is null
          and v.source_table = 'wiki_claim'
          and c.id is null
        limit 1
        """,
        (persona_id,),
    ).fetchone()
    if missing_claim is not None:
        return True
    missing_style = connection.execute(
        """
        select 1
        from vector_index_item v
        left join style_example s on s.id = v.source_id
        where v.persona_id = ?
          and v.deleted_at is null
          and v.source_table = 'style_example'
          and s.id is null
        limit 1
        """,
        (persona_id,),
    ).fetchone()
    return missing_style is not None
