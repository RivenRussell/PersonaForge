from collections.abc import Callable
from datetime import UTC, datetime
import sqlite3


Migration = tuple[int, Callable[[sqlite3.Connection], None]]


def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute(
        "create table if not exists schema_migration(version integer primary key, applied_at text not null)"
    )
    for version, migration in MIGRATIONS:
        already_applied = connection.execute(
            "select 1 from schema_migration where version = ?", (version,)
        ).fetchone()
        if already_applied is None:
            migration(connection)
            connection.execute(
                "insert into schema_migration(version, applied_at) values(?, ?)",
                (version, datetime.now(tz=UTC).isoformat()),
            )
    connection.commit()


def configure_file_connection(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute("PRAGMA journal_mode=WAL")


def _migration_001_create_mvp_tables(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        create table if not exists persona (
            id text primary key,
            display_name text not null,
            target_sender_id text,
            created_at text not null,
            updated_at text
        );

        create table if not exists authorization (
            id text primary key,
            persona_id text not null,
            granted_by text not null,
            note text not null,
            source_label text,
            created_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists import_job (
            id text primary key,
            persona_id text,
            source text not null,
            status text not null,
            target_sender_id text,
            message_count integer,
            created_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists message (
            id text primary key,
            import_job_id text,
            persona_id text,
            source text not null,
            conversation_id text not null,
            message_id text not null,
            timestamp text,
            sender_id text not null,
            sender_name text not null,
            is_target integer not null,
            chat_type text not null,
            content text not null,
            message_type text not null,
            raw_json text not null,
            foreign key(import_job_id) references import_job(id) on delete cascade,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists wiki_source (
            id text primary key,
            persona_id text not null,
            source_type text not null,
            filename text,
            content_text text not null,
            metadata_json text not null,
            created_at text not null,
            deleted_at text,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists wiki_entry (
            id text primary key,
            persona_id text not null,
            entry_type text not null,
            status text not null,
            title text not null,
            content text not null,
            confidence real not null,
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists wiki_entry_source (
            wiki_entry_id text not null,
            wiki_source_id text not null,
            quote text not null,
            location_json text not null,
            primary key(wiki_entry_id, wiki_source_id),
            foreign key(wiki_entry_id) references wiki_entry(id) on delete cascade,
            foreign key(wiki_source_id) references wiki_source(id) on delete cascade
        );

        create table if not exists style_profile (
            id text primary key,
            persona_id text not null,
            status text not null,
            profile_json text not null,
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists style_example (
            id text primary key,
            persona_id text not null,
            message_id text,
            content text not null,
            metadata_json text not null,
            created_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists model_provider (
            id text primary key,
            provider_type text not null,
            base_url text not null,
            api_key text,
            chat_model text not null,
            embedding_model text not null,
            timeout_seconds integer not null,
            cloud_privacy_confirmed integer not null,
            is_active integer not null default 0,
            created_at text not null,
            updated_at text not null
        );

        create table if not exists chat_session (
            id text primary key,
            persona_id text,
            provider_id text,
            title text not null,
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade,
            foreign key(provider_id) references model_provider(id) on delete set null
        );

        create table if not exists chat_message (
            id text primary key,
            session_id text not null,
            role text not null,
            content text not null,
            citations_json text not null,
            provider_metadata_json text not null,
            created_at text not null,
            foreign key(session_id) references chat_session(id) on delete cascade
        );

        create table if not exists vector_index_item (
            id text primary key,
            persona_id text not null,
            item_type text not null,
            source_table text not null,
            source_id text not null,
            embedding_model text not null,
            content_hash text not null,
            embedding_json text not null,
            deleted_at text,
            created_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create unique index if not exists ux_message_identity
        on message(source, conversation_id, message_id);

        create unique index if not exists ux_active_provider
        on model_provider(is_active)
        where is_active = 1;

        create unique index if not exists ux_vector_source
        on vector_index_item(source_table, source_id, embedding_model);
        """
    )


def _migration_002_split_embedding_provider(connection: sqlite3.Connection) -> None:
    columns = {
        row[1]
        for row in connection.execute("pragma table_info(model_provider)").fetchall()
    }
    additions = {
        "embedding_provider_type": "text not null default 'local'",
        "embedding_base_url": "text",
        "embedding_api_key": "text",
    }
    for name, definition in additions.items():
        if name not in columns:
            connection.execute(f"alter table model_provider add column {name} {definition}")


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"pragma table_info({table})").fetchall()}


def _add_columns(
    connection: sqlite3.Connection,
    table: str,
    additions: dict[str, str],
) -> None:
    columns = _table_columns(connection, table)
    for name, definition in additions.items():
        if name not in columns:
            connection.execute(f"alter table {table} add column {name} {definition}")


def _migration_003_add_v2_schema(connection: sqlite3.Connection) -> None:
    _add_columns(connection, "persona", {"label": "text"})
    _backfill_persona_labels(connection)

    _add_columns(
        connection,
        "import_job",
        {
            "progress_current": "integer not null default 0",
            "progress_total": "integer not null default 0",
            "error_summary": "text",
            "staging_path": "text",
            "preview_json": "text",
            "updated_at": "text",
        },
    )

    _add_columns(
        connection,
        "wiki_source",
        {
            "source_kind": "text",
            "visibility": "text not null default 'private'",
            "content_hash": "text",
            "linked_import_job_id": "text",
        },
    )
    connection.execute("update wiki_source set source_kind = source_type where source_kind is null")

    connection.executescript(
        """
        create table if not exists persona_alias (
            id text primary key,
            persona_id text not null,
            alias_type text not null,
            alias_value text not null,
            source_label text,
            created_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists wiki_claim (
            id text primary key,
            persona_id text not null,
            source_id text,
            claim_type text not null,
            status text not null,
            text text not null,
            subject_text text,
            predicate text,
            object_text text,
            confidence real not null default 0,
            evidence_quote text,
            location_json text not null default '{}',
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade,
            foreign key(source_id) references wiki_source(id) on delete set null
        );

        create table if not exists wiki_entity (
            id text primary key,
            persona_id text not null,
            entity_type text not null,
            name text not null,
            normalized_name text not null,
            metadata_json text not null default '{}',
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade
        );

        create table if not exists wiki_relation (
            id text primary key,
            persona_id text not null,
            source_claim_id text,
            from_entity_id text not null,
            to_entity_id text not null,
            relation_type text not null,
            confidence real not null default 0,
            status text not null,
            metadata_json text not null default '{}',
            created_at text not null,
            updated_at text not null,
            foreign key(persona_id) references persona(id) on delete cascade,
            foreign key(source_claim_id) references wiki_claim(id) on delete set null,
            foreign key(from_entity_id) references wiki_entity(id) on delete cascade,
            foreign key(to_entity_id) references wiki_entity(id) on delete cascade
        );

        create unique index if not exists ux_persona_label on persona(label);

        create unique index if not exists ux_persona_alias_value
        on persona_alias(persona_id, alias_type, alias_value);

        create unique index if not exists ux_wiki_claim_source_text
        on wiki_claim(persona_id, source_id, text);

        create unique index if not exists ux_wiki_entity_normalized
        on wiki_entity(persona_id, entity_type, normalized_name);

        create unique index if not exists ux_wiki_relation_claim_type
        on wiki_relation(persona_id, source_claim_id, relation_type, from_entity_id, to_entity_id);

        create unique index if not exists ux_vector_source_v2
        on vector_index_item(persona_id, source_table, source_id, embedding_model);
        """
    )


def _migration_004_add_chat_scope(connection: sqlite3.Connection) -> None:
    _add_columns(
        connection,
        "chat_session",
        {"knowledge_scope": "text not null default 'personal'"},
    )


def _backfill_persona_labels(connection: sqlite3.Connection) -> None:
    rows = connection.execute(
        """
        select id, display_name, label
        from persona
        order by created_at, id
        """
    ).fetchall()
    used: set[str] = set()
    for row in rows:
        current = (row["label"] or "").strip()
        if current and current not in used:
            used.add(current)
            continue

        base = (row["display_name"] or row["id"]).strip() or row["id"]
        label = base
        if label in used:
            label = f"{base}-{row['id']}"
        suffix = 2
        while label in used:
            label = f"{base}-{row['id']}-{suffix}"
            suffix += 1
        used.add(label)
        connection.execute("update persona set label = ? where id = ?", (label, row["id"]))


MIGRATIONS: tuple[Migration, ...] = (
    (1, _migration_001_create_mvp_tables),
    (2, _migration_002_split_embedding_provider),
    (3, _migration_003_add_v2_schema),
    (4, _migration_004_add_chat_scope),
)
