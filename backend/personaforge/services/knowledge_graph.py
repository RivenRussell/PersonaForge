from dataclasses import dataclass
from datetime import UTC, datetime
import json
import sqlite3
from hashlib import sha256


@dataclass(frozen=True)
class KnowledgeGraphRebuildResult:
    entity_count: int
    relation_count: int


def rebuild_graph_for_persona(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
) -> KnowledgeGraphRebuildResult:
    persona = connection.execute(
        "select id, display_name from persona where id = ?",
        (persona_id,),
    ).fetchone()
    if persona is None:
        raise ValueError("persona not found")

    with connection:
        connection.execute("delete from wiki_relation where persona_id = ?", (persona_id,))

        persona_entity_id = _upsert_entity(
            connection,
            persona_id=persona_id,
            entity_type="persona",
            name=str(persona["display_name"]),
        )

        relation_count = 0
        claims = connection.execute(
            """
            select id, claim_type, text, subject_text, predicate, object_text, confidence
            from wiki_claim
            where persona_id = ? and status = 'confirmed'
            order by created_at, id
            """,
            (persona_id,),
        ).fetchall()
        for claim in claims:
            object_text = (claim["object_text"] or "").strip()
            if not object_text:
                continue
            object_entity_id = _upsert_entity(
                connection,
                persona_id=persona_id,
                entity_type=_entity_type(str(claim["claim_type"])),
                name=object_text,
            )
            cursor = connection.execute(
                """
                insert or ignore into wiki_relation(
                    id, persona_id, source_claim_id, from_entity_id, to_entity_id,
                    relation_type, confidence, status, metadata_json, created_at, updated_at
                )
                values(?, ?, ?, ?, ?, ?, ?, 'confirmed', ?, ?, ?)
                """,
                (
                    _relation_id(persona_id, str(claim["id"]), persona_entity_id, object_entity_id),
                    persona_id,
                    str(claim["id"]),
                    persona_entity_id,
                    object_entity_id,
                    _relation_type(str(claim["claim_type"]), claim["predicate"]),
                    float(claim["confidence"]),
                    json.dumps({"claim_text": claim["text"]}, ensure_ascii=False, separators=(",", ":")),
                    _now(),
                    _now(),
                ),
            )
            if cursor.rowcount == 1:
                relation_count += 1

    entity_count = connection.execute(
        "select count(*) from wiki_entity where persona_id = ?",
        (persona_id,),
    ).fetchone()[0]
    return KnowledgeGraphRebuildResult(entity_count=int(entity_count), relation_count=relation_count)


def _upsert_entity(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    entity_type: str,
    name: str,
) -> str:
    normalized = name.strip().lower()
    entity_id = _entity_id(persona_id, entity_type, normalized)
    now = _now()
    connection.execute(
        """
        insert or ignore into wiki_entity(
            id, persona_id, entity_type, name, normalized_name,
            metadata_json, created_at, updated_at
        )
        values(?, ?, ?, ?, ?, '{}', ?, ?)
        """,
        (entity_id, persona_id, entity_type, name.strip(), normalized, now, now),
    )
    return entity_id


def _entity_type(claim_type: str) -> str:
    if claim_type == "preference":
        return "preference"
    if claim_type == "relationship":
        return "person"
    if claim_type == "timeline":
        return "event"
    if claim_type == "boundary":
        return "boundary"
    return "topic"


def _relation_type(claim_type: str, predicate: object) -> str:
    predicate_text = str(predicate or "").lower()
    if "dislike" in predicate_text:
        return "dislikes"
    if claim_type == "preference":
        return "prefers"
    if claim_type == "relationship":
        return "knows"
    if "work" in predicate_text:
        return "works_at"
    if "live" in predicate_text:
        return "lives_in"
    if claim_type == "boundary":
        return "has_boundary"
    return "mentions"


def _entity_id(persona_id: str, entity_type: str, normalized_name: str) -> str:
    digest = sha256(f"{persona_id}\n{entity_type}\n{normalized_name}".encode("utf-8")).hexdigest()[:24]
    return f"entity_{digest}"


def _relation_id(persona_id: str, claim_id: str, from_entity_id: str, to_entity_id: str) -> str:
    digest = sha256(
        f"{persona_id}\n{claim_id}\n{from_entity_id}\n{to_entity_id}".encode("utf-8")
    ).hexdigest()[:24]
    return f"relation_{digest}"


def _now() -> str:
    return datetime.now(tz=UTC).isoformat()
