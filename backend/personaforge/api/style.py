import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from personaforge.db.sqlite import get_connection
from personaforge.schemas.style import StyleExampleView, StyleProfileResult
from personaforge.services.style import rebuild_style_profile


router = APIRouter(prefix="/api/style", tags=["style"])


@router.post("/rebuild")
def rebuild_style_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> StyleProfileResult:
    persona_id = _get_single_persona_id(connection)
    result = rebuild_style_profile(connection, persona_id=persona_id)
    return _with_examples(connection, persona_id, result)


@router.get("/profile")
def get_style_profile_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> StyleProfileResult:
    persona_id = _get_single_persona_id(connection)
    row = connection.execute(
        """
        select profile_json
        from style_profile
        where persona_id = ?
        order by created_at desc
        limit 1
        """,
        (persona_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Style profile has not been built.")
    return _with_examples(
        connection,
        persona_id,
        StyleProfileResult.model_validate(json.loads(row["profile_json"])),
    )


def _with_examples(
    connection: sqlite3.Connection,
    persona_id: str,
    result: StyleProfileResult,
) -> StyleProfileResult:
    examples = [
        StyleExampleView(
            id=str(row["id"]),
            message_id=None if row["message_id"] is None else str(row["message_id"]),
            content=str(row["content"]),
        )
        for row in connection.execute(
            """
            select id, message_id, content
            from style_example
            where persona_id = ?
            order by created_at, id
            limit 20
            """,
            (persona_id,),
        ).fetchall()
    ]
    return result.model_copy(update={"examples": examples})


def _get_single_persona_id(connection: sqlite3.Connection) -> str:
    row = connection.execute("select id from persona order by created_at limit 1").fetchone()
    if row is None:
        raise HTTPException(
            status_code=409,
            detail="Import chat data and select a target persona before rebuilding style.",
        )
    return str(row["id"])
