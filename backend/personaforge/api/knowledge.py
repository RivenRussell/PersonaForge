import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from personaforge.db.sqlite import get_connection
from personaforge.schemas.knowledge import (
    KnowledgeClaimUpdateRequest,
    KnowledgeClaimView,
    KnowledgeClaimsResponse,
    KnowledgeCompileRequest,
    KnowledgeCompileResponse,
    KnowledgeSourceCreateRequest,
    KnowledgeSourceCreateResponse,
    KnowledgeSourcesResponse,
)
from personaforge.services.knowledge_compile import compile_source_to_claims
from personaforge.services.knowledge_sources import (
    create_knowledge_source,
    delete_knowledge_source,
    list_knowledge_sources,
)


router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class GraphNode(BaseModel):
    data: dict


class GraphEdge(BaseModel):
    data: dict


class KnowledgeGraphResponse(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    truncated: bool = False
    counts: dict[str, int] = Field(default_factory=dict)


@router.get("/sources")
def list_sources_route(
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> KnowledgeSourcesResponse:
    try:
        sources = list_knowledge_sources(connection, persona_id=persona_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Persona not found.") from exc
    return KnowledgeSourcesResponse(sources=sources)


@router.post("/sources")
def create_source_route(
    request: KnowledgeSourceCreateRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> KnowledgeSourceCreateResponse:
    try:
        source_id = create_knowledge_source(connection, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid knowledge source request.") from exc
    return KnowledgeSourceCreateResponse(source_id=source_id)


@router.delete("/sources/{source_id}")
def delete_source_route(
    source_id: str,
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    try:
        delete_knowledge_source(connection, persona_id=persona_id, source_id=source_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Knowledge source not found.") from exc
    return {"ok": True}


@router.post("/compile")
def compile_source_route(
    request: KnowledgeCompileRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> KnowledgeCompileResponse:
    try:
        result = compile_source_to_claims(
            connection,
            persona_id=request.persona_id,
            source_id=request.source_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Knowledge source not found.") from exc
    return KnowledgeCompileResponse(
        created_claim_count=result.created_claim_count,
        skipped_duplicate_count=result.skipped_duplicate_count,
    )


@router.get("/claims")
def list_claims_route(
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> KnowledgeClaimsResponse:
    rows = connection.execute(
        """
        select
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        from wiki_claim
        where persona_id = ?
        order by created_at, id
        """,
        (persona_id,),
    ).fetchall()
    return KnowledgeClaimsResponse(claims=[_claim_view(row) for row in rows])


@router.patch("/claims/{claim_id}")
def update_claim_route(
    claim_id: str,
    request: KnowledgeClaimUpdateRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    row = connection.execute(
        "select status from wiki_claim where id = ? and persona_id = ?",
        (claim_id, request.persona_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Knowledge claim not found.")
    if not _allowed_transition(str(row["status"]), request.status):
        raise HTTPException(status_code=400, detail="Invalid claim status transition.")
    cursor = connection.execute(
        """
        update wiki_claim
        set status = ?, updated_at = datetime('now')
        where id = ? and persona_id = ?
        """,
        (request.status, claim_id, request.persona_id),
    )
    connection.commit()
    return {"ok": cursor.rowcount == 1}


@router.delete("/claims/{claim_id}")
def delete_claim_route(
    claim_id: str,
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    cursor = connection.execute(
        "delete from wiki_claim where id = ? and persona_id = ?",
        (claim_id, persona_id),
    )
    connection.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Knowledge claim not found.")
    return {"ok": True}


@router.get("/graph")
def get_graph_route(
    persona_id: str,
    scope: Literal["personal", "personal_shared"] = "personal",
    status: str | None = None,
    type: str | None = None,
    source_id: str | None = None,
    limit: int = 500,
    connection: sqlite3.Connection = Depends(get_connection),
) -> KnowledgeGraphResponse:
    persona_ids = _graph_persona_ids(connection, persona_id, scope)
    if not persona_ids:
        raise HTTPException(status_code=404, detail="Persona not found.")
    entity_rows = _graph_entity_rows(connection, persona_ids, limit=limit + 1)
    truncated = len(entity_rows) > limit
    entity_rows = entity_rows[:limit]
    node_ids = {row["id"] for row in entity_rows}
    relation_rows = _graph_relation_rows(
        connection,
        persona_ids,
        node_ids,
        status=status,
        claim_type=type,
        source_id=source_id,
        limit=limit + 1,
    )
    truncated = truncated or len(relation_rows) > limit
    relation_rows = relation_rows[:limit]
    nodes = [
        GraphNode(
            data={
                "id": row["id"],
                "label": row["name"],
                "type": row["entity_type"],
                "status": "confirmed",
                "persona_id": row["persona_id"],
                "source_id": None,
                "claim_id": None,
            }
        )
        for row in entity_rows
    ]
    edges = [
        GraphEdge(
            data={
                "id": row["id"],
                "source": row["from_entity_id"],
                "target": row["to_entity_id"],
                "label": row["relation_type"],
                "relation_type": row["relation_type"],
                "claim_id": row["source_claim_id"],
                "status": row["status"],
            }
        )
        for row in relation_rows
    ]
    return KnowledgeGraphResponse(
        nodes=nodes,
        edges=edges,
        truncated=truncated,
        counts=_graph_counts(connection, persona_ids),
    )


def _claim_view(row: sqlite3.Row) -> KnowledgeClaimView:
    return KnowledgeClaimView(
        id=str(row["id"]),
        persona_id=str(row["persona_id"]),
        source_id=None if row["source_id"] is None else str(row["source_id"]),
        claim_type=str(row["claim_type"]),
        status=row["status"],
        text=str(row["text"]),
        subject_text=None if row["subject_text"] is None else str(row["subject_text"]),
        predicate=None if row["predicate"] is None else str(row["predicate"]),
        object_text=None if row["object_text"] is None else str(row["object_text"]),
        confidence=float(row["confidence"]),
        evidence_quote=None if row["evidence_quote"] is None else str(row["evidence_quote"]),
        location_json=str(row["location_json"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _allowed_transition(current: str, new: str) -> bool:
    allowed = {
        "pending": {"confirmed", "rejected", "conflict", "pending"},
        "conflict": {"pending", "conflict"},
        "confirmed": {"pending", "confirmed", "conflict"},
        "rejected": {"pending", "rejected"},
    }
    return new in allowed.get(current, set())


def _graph_persona_ids(
    connection: sqlite3.Connection,
    persona_id: str,
    scope: str,
) -> list[str]:
    row = connection.execute("select id from persona where id = ?", (persona_id,)).fetchone()
    if row is None:
        return []
    persona_ids = [persona_id]
    if scope == "personal_shared":
        shared_rows = connection.execute(
            """
            select distinct persona_id
            from wiki_source
            where visibility = 'shared' and deleted_at is null and persona_id <> ?
            order by persona_id
            """,
            (persona_id,),
        ).fetchall()
        persona_ids.extend(str(shared["persona_id"]) for shared in shared_rows)
    return persona_ids


def _graph_entity_rows(
    connection: sqlite3.Connection,
    persona_ids: list[str],
    *,
    limit: int,
) -> list[sqlite3.Row]:
    placeholders = ",".join("?" for _ in persona_ids)
    return connection.execute(
        f"""
        select id, persona_id, entity_type, name
        from wiki_entity
        where persona_id in ({placeholders})
        order by persona_id, created_at, id
        limit ?
        """,
        (*persona_ids, limit),
    ).fetchall()


def _graph_relation_rows(
    connection: sqlite3.Connection,
    persona_ids: list[str],
    node_ids: set[str],
    *,
    status: str | None,
    claim_type: str | None,
    source_id: str | None,
    limit: int,
) -> list[sqlite3.Row]:
    if not node_ids:
        return []
    persona_placeholders = ",".join("?" for _ in persona_ids)
    node_placeholders = ",".join("?" for _ in node_ids)
    conditions = [
        f"relation.persona_id in ({persona_placeholders})",
        f"relation.from_entity_id in ({node_placeholders})",
        f"relation.to_entity_id in ({node_placeholders})",
    ]
    params: list[str | int] = [*persona_ids, *node_ids, *node_ids]
    if status:
        conditions.append("claim.status = ?")
        params.append(status)
    if claim_type:
        conditions.append("claim.claim_type = ?")
        params.append(claim_type)
    if source_id:
        conditions.append("claim.source_id = ?")
        params.append(source_id)
    params.append(limit)
    return connection.execute(
        f"""
        select
            relation.id,
            relation.from_entity_id,
            relation.to_entity_id,
            relation.relation_type,
            relation.source_claim_id,
            relation.status
        from wiki_relation relation
        left join wiki_claim claim on claim.id = relation.source_claim_id
        where {" and ".join(conditions)}
        order by relation.persona_id, relation.created_at, relation.id
        limit ?
        """,
        params,
    ).fetchall()


def _graph_counts(connection: sqlite3.Connection, persona_ids: list[str]) -> dict[str, int]:
    placeholders = ",".join("?" for _ in persona_ids)
    rows = connection.execute(
        f"""
        select status, count(*) as count
        from wiki_claim
        where persona_id in ({placeholders})
        group by status
        """,
        persona_ids,
    ).fetchall()
    counts = {"nodes": 0, "edges": 0, "confirmed": 0, "pending": 0, "conflict": 0}
    counts["nodes"] = int(
        connection.execute(
            f"select count(*) from wiki_entity where persona_id in ({placeholders})",
            persona_ids,
        ).fetchone()[0]
    )
    counts["edges"] = int(
        connection.execute(
            f"select count(*) from wiki_relation where persona_id in ({placeholders})",
            persona_ids,
        ).fetchone()[0]
    )
    for row in rows:
        if row["status"] in counts:
            counts[row["status"]] = int(row["count"])
    return counts
