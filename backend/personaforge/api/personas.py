import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from personaforge.db.sqlite import get_connection
from personaforge.schemas.personas import (
    PersonaAliasesResponse,
    PersonaCreateRequest,
    PersonaCreateResponse,
    PersonaListResponse,
    PersonaUpdateRequest,
    PersonaView,
)
from personaforge.services.deletion import delete_persona_data
from personaforge.services.personas import (
    create_persona,
    list_persona_aliases,
    list_personas,
    persona_exists,
    update_persona,
)


router = APIRouter(tags=["persona"])


class PersonaDeleteResponse(BaseModel):
    deleted: bool
    counts: dict[str, int]


@router.get("/api/personas")
def list_personas_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaListResponse:
    return PersonaListResponse(personas=list_personas(connection))


@router.post("/api/personas")
def create_persona_route(
    request: PersonaCreateRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaCreateResponse:
    try:
        persona_id = create_persona(connection, request)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="人物标签已存在。") from exc
    return PersonaCreateResponse(persona_id=persona_id)


@router.patch("/api/personas/{persona_id}")
def update_persona_route(
    persona_id: str,
    request: PersonaUpdateRequest,
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaView:
    try:
        updated = update_persona(connection, persona_id, request)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="人物标签已存在。") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Persona not found.")
    for persona in list_personas(connection):
        if persona.id == persona_id:
            return persona
    raise HTTPException(status_code=404, detail="Persona not found.")


@router.get("/api/personas/{persona_id}/aliases")
def list_persona_aliases_route(
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaAliasesResponse:
    if not persona_exists(connection, persona_id):
        raise HTTPException(status_code=404, detail="Persona not found.")
    return PersonaAliasesResponse(aliases=list_persona_aliases(connection, persona_id))


@router.delete("/api/personas/{persona_id}")
def delete_persona_by_id_route(
    persona_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaDeleteResponse:
    if not persona_exists(connection, persona_id):
        raise HTTPException(status_code=404, detail="Persona not found.")
    result = delete_persona_data(connection, persona_id=persona_id)
    return PersonaDeleteResponse(deleted=result.deleted_persona_id is not None, counts=result.counts)


@router.delete("/api/persona")
def delete_persona_route(
    persona_id: str | None = None,
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaDeleteResponse:
    resolved_persona_id = _resolve_legacy_persona_id(connection, persona_id)
    if resolved_persona_id is None:
        return PersonaDeleteResponse(deleted=False, counts={})
    result = delete_persona_data(connection, persona_id=resolved_persona_id)
    return PersonaDeleteResponse(deleted=True, counts=result.counts)


def _resolve_legacy_persona_id(
    connection: sqlite3.Connection,
    persona_id: str | None,
) -> str | None:
    if persona_id is not None:
        row = connection.execute("select id from persona where id = ?", (persona_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Persona not found.")
        return str(row["id"])

    rows = connection.execute(
        "select id from persona order by created_at, id limit 2"
    ).fetchall()
    if not rows:
        return None
    if len(rows) > 1:
        raise HTTPException(status_code=409, detail="存在多个人物画像，请提供 persona_id。")
    return str(rows[0]["id"])
