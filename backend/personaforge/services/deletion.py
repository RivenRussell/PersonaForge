from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class DeletionResult:
    deleted_persona_id: str | None
    counts: dict[str, int]


def delete_persona_data(connection: sqlite3.Connection, *, persona_id: str) -> DeletionResult:
    counts: dict[str, int] = {}
    session_ids = [
        row["id"]
        for row in connection.execute(
            "select id from chat_session where persona_id = ?",
            (persona_id,),
        )
    ]
    wiki_entry_ids = [
        row["id"]
        for row in connection.execute(
            "select id from wiki_entry where persona_id = ?",
            (persona_id,),
        )
    ]
    wiki_source_ids = [
        row["id"]
        for row in connection.execute(
            "select id from wiki_source where persona_id = ?",
            (persona_id,),
        )
    ]

    with connection:
        if wiki_entry_ids or wiki_source_ids:
            counts["wiki_entry_source"] = _delete_join_rows(
                connection,
                wiki_entry_ids,
                wiki_source_ids,
            )
        else:
            counts["wiki_entry_source"] = 0

        counts["chat_message"] = _delete_where_in(
            connection,
            "chat_message",
            "session_id",
            session_ids,
        )
        for table in [
            "vector_index_item",
            "style_example",
            "style_profile",
            "wiki_entry",
            "wiki_source",
            "message",
            "import_job",
            "authorization",
            "chat_session",
        ]:
            counts[table] = _delete_by_persona(connection, table, persona_id)
        cursor = connection.execute("delete from persona where id = ?", (persona_id,))
        counts["persona"] = cursor.rowcount

    return DeletionResult(deleted_persona_id=persona_id, counts=counts)


def _delete_join_rows(
    connection: sqlite3.Connection,
    wiki_entry_ids: list[str],
    wiki_source_ids: list[str],
) -> int:
    total = 0
    total += _delete_where_in(connection, "wiki_entry_source", "wiki_entry_id", wiki_entry_ids)
    total += _delete_where_in(connection, "wiki_entry_source", "wiki_source_id", wiki_source_ids)
    return total


def _delete_where_in(
    connection: sqlite3.Connection,
    table: str,
    column: str,
    values: list[str],
) -> int:
    if not values:
        return 0
    placeholders = ",".join("?" for _ in values)
    cursor = connection.execute(
        f"delete from {table} where {column} in ({placeholders})",
        values,
    )
    return cursor.rowcount


def _delete_by_persona(
    connection: sqlite3.Connection,
    table: str,
    persona_id: str,
) -> int:
    cursor = connection.execute(f"delete from {table} where persona_id = ?", (persona_id,))
    return cursor.rowcount
