import sqlite3

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from personaforge.db.sqlite import get_connection
from personaforge.services.deletion import delete_persona_data


router = APIRouter(tags=["persona"])


class PersonaDeleteResponse(BaseModel):
    deleted: bool
    counts: dict[str, int]


@router.delete("/api/persona")
def delete_persona_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> PersonaDeleteResponse:
    row = connection.execute("select id from persona order by created_at limit 1").fetchone()
    if row is None:
        return PersonaDeleteResponse(deleted=False, counts={})
    result = delete_persona_data(connection, persona_id=row["id"])
    return PersonaDeleteResponse(deleted=True, counts=result.counts)
