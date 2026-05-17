from datetime import UTC, datetime
import sqlite3
from uuid import uuid4

from personaforge.schemas.personas import (
    PersonaAliasView,
    PersonaCreateRequest,
    PersonaUpdateRequest,
    PersonaView,
)


def create_persona(connection: sqlite3.Connection, request: PersonaCreateRequest) -> str:
    persona_id = f"persona_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    with connection:
        connection.execute(
            """
            insert into persona(id, label, display_name, target_sender_id, created_at, updated_at)
            values(?, ?, ?, ?, ?, ?)
            """,
            (
                persona_id,
                request.label,
                request.display_name,
                request.target_sender_id,
                now,
                now,
            ),
        )
    return persona_id


def list_personas(connection: sqlite3.Connection) -> list[PersonaView]:
    rows = connection.execute(
        """
        select
            p.id,
            p.label,
            p.display_name,
            p.target_sender_id,
            p.created_at,
            p.updated_at,
            count(distinct pa.id) as alias_count,
            count(distinct m.id) as message_count,
            count(distinct ws.id) as source_count
        from persona p
        left join persona_alias pa on pa.persona_id = p.id
        left join message m on m.persona_id = p.id
        left join wiki_source ws on ws.persona_id = p.id and ws.deleted_at is null
        group by p.id
        order by p.created_at, p.id
        """
    ).fetchall()
    return [_persona_view(row) for row in rows]


def update_persona(
    connection: sqlite3.Connection,
    persona_id: str,
    request: PersonaUpdateRequest,
) -> bool:
    updates: list[str] = []
    values: list[str] = []
    if request.label is not None:
        updates.append("label = ?")
        values.append(request.label)
    if request.display_name is not None:
        updates.append("display_name = ?")
        values.append(request.display_name)
    if not updates:
        return persona_exists(connection, persona_id)
    updates.append("updated_at = ?")
    values.append(datetime.now(tz=UTC).isoformat())
    values.append(persona_id)
    with connection:
        cursor = connection.execute(
            f"update persona set {', '.join(updates)} where id = ?",
            values,
        )
    return cursor.rowcount > 0


def list_persona_aliases(connection: sqlite3.Connection, persona_id: str) -> list[PersonaAliasView]:
    rows = connection.execute(
        """
        select id, alias_type, alias_value, source_label, created_at
        from persona_alias
        where persona_id = ?
        order by created_at, id
        """,
        (persona_id,),
    ).fetchall()
    return [
        PersonaAliasView(
            id=str(row["id"]),
            alias_type=str(row["alias_type"]),
            alias_value=str(row["alias_value"]),
            source_label=None if row["source_label"] is None else str(row["source_label"]),
            created_at=str(row["created_at"]),
        )
        for row in rows
    ]


def persona_exists(connection: sqlite3.Connection, persona_id: str) -> bool:
    row = connection.execute("select 1 from persona where id = ?", (persona_id,)).fetchone()
    return row is not None


def _persona_view(row: sqlite3.Row) -> PersonaView:
    return PersonaView(
        id=str(row["id"]),
        label=str(row["label"]),
        display_name=str(row["display_name"]),
        target_sender_id=None if row["target_sender_id"] is None else str(row["target_sender_id"]),
        alias_count=int(row["alias_count"]),
        message_count=int(row["message_count"]),
        source_count=int(row["source_count"]),
        created_at=str(row["created_at"]),
        updated_at=None if row["updated_at"] is None else str(row["updated_at"]),
    )
