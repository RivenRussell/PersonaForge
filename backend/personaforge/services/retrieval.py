from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
import json
import math
import re
import sqlite3
from typing import Protocol
from uuid import uuid4


class EmbeddingProvider(Protocol):
    model: str

    def embed(self, text: str) -> list[float]:
        ...


class HashingEmbeddingProvider:
    def __init__(self, model: str, dimensions: int = 64) -> None:
        self.model = model
        self._dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for token in re.findall(r"[\w\u4e00-\u9fff]+", text.lower()):
            index = int(sha256(token.encode("utf-8")).hexdigest()[:8], 16) % self._dimensions
            vector[index] += 1.0
        return vector


@dataclass(frozen=True)
class RetrievalResult:
    source_table: str
    source_id: str
    content: str
    score: float


@dataclass(frozen=True)
class RetrievalResponse:
    results: list[RetrievalResult]
    needs_rebuild: bool


@dataclass(frozen=True)
class VectorRebuildResult:
    indexed_count: int
    embedding_model: str


@dataclass(frozen=True)
class KnowledgeContext:
    text: str
    citations: list[dict]
    needs_rebuild: bool = False
    embedding_model: str | None = None
    retrieval_mode: str = "fallback_sql"


def rebuild_vector_index(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    embedding_provider: EmbeddingProvider,
) -> VectorRebuildResult:
    now = datetime.now(tz=UTC).isoformat()
    rows = _indexable_rows(connection, persona_id)
    connection.execute("delete from vector_index_item where persona_id = ?", (persona_id,))
    for item_type, source_table, source_id, content in rows:
        embedding = embedding_provider.embed(content)
        content_hash = sha256(content.encode("utf-8")).hexdigest()
        connection.execute(
            """
            insert into vector_index_item(
                id, persona_id, item_type, source_table, source_id,
                embedding_model, content_hash, embedding_json, deleted_at, created_at
            )
            values(?, ?, ?, ?, ?, ?, ?, ?, null, ?)
            """,
            (
                f"vector_{uuid4().hex}",
                persona_id,
                item_type,
                source_table,
                source_id,
                embedding_provider.model,
                content_hash,
                json.dumps(embedding, separators=(",", ":")),
                now,
            ),
        )
    connection.commit()
    return VectorRebuildResult(indexed_count=len(rows), embedding_model=embedding_provider.model)


def retrieve_context(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    query: str,
    embedding_provider: EmbeddingProvider,
    limit: int = 6,
) -> RetrievalResponse:
    rows = connection.execute(
        """
        select source_table, source_id, embedding_model, embedding_json
        from vector_index_item
        where persona_id = ? and deleted_at is null
        """,
        (persona_id,),
    ).fetchall()
    if any(row["embedding_model"] != embedding_provider.model for row in rows):
        return RetrievalResponse(results=[], needs_rebuild=True)
    if not rows:
        return RetrievalResponse(results=[], needs_rebuild=True)

    query_embedding = embedding_provider.embed(query)
    scored: list[RetrievalResult] = []
    missing_source_count = 0
    for row in rows:
        content = _source_content(connection, row["source_table"], row["source_id"])
        if content is None:
            missing_source_count += 1
            continue
        score = _cosine(query_embedding, json.loads(row["embedding_json"]))
        scored.append(
            RetrievalResult(
                source_table=row["source_table"],
                source_id=row["source_id"],
                content=content,
                score=score,
            )
        )
    if missing_source_count:
        return RetrievalResponse(results=scored[:limit], needs_rebuild=True)
    scored.sort(key=lambda result: result.score, reverse=True)
    return RetrievalResponse(results=scored[:limit], needs_rebuild=False)


def retrieve_vector_chat_context(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    query: str,
    scope: str,
    embedding_provider: EmbeddingProvider,
    limit: int = 8,
) -> KnowledgeContext:
    if scope not in {"personal", "personal_shared"}:
        raise ValueError("Unsupported knowledge scope.")
    persona_ids = _knowledge_scope_persona_ids(connection, persona_id, scope)
    if not persona_ids:
        raise ValueError("Persona not found.")

    rows = _vector_candidate_rows(connection, persona_ids)
    if not rows:
        return KnowledgeContext(
            text="",
            citations=[],
            needs_rebuild=True,
            embedding_model=embedding_provider.model,
            retrieval_mode="none",
        )

    query_embedding = embedding_provider.embed(query)
    scored: list[tuple[float, dict]] = []
    needs_rebuild = False
    for row in rows:
        metadata = _vector_source_metadata(
            connection,
            source_table=str(row["source_table"]),
            source_id=str(row["source_id"]),
            index_persona_id=str(row["persona_id"]),
            owner_persona_id=persona_id,
            scope=scope,
        )
        if metadata is None:
            continue
        if row["embedding_model"] != embedding_provider.model:
            needs_rebuild = True
            continue
        try:
            score = _cosine(query_embedding, json.loads(row["embedding_json"]))
        except (TypeError, ValueError):
            needs_rebuild = True
            continue
        scored.append((score, metadata))

    if not scored:
        return KnowledgeContext(
            text="",
            citations=[],
            needs_rebuild=True,
            embedding_model=embedding_provider.model,
            retrieval_mode="none",
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    citations = [metadata for _, metadata in scored[:limit]]
    return KnowledgeContext(
        text="\n".join(str(citation.get("quote", "")) for citation in citations),
        citations=citations,
        needs_rebuild=needs_rebuild,
        embedding_model=embedding_provider.model,
        retrieval_mode="vector",
    )


def retrieve_knowledge_context(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    query: str,
    scope: str = "personal",
    limit: int = 8,
) -> KnowledgeContext:
    if scope not in {"personal", "personal_shared"}:
        raise ValueError("Unsupported knowledge scope.")
    persona_ids = _knowledge_scope_persona_ids(connection, persona_id, scope)
    if not persona_ids:
        raise ValueError("Persona not found.")

    rows = _knowledge_claim_rows(connection, persona_ids, owner_persona_id=persona_id, limit=limit)
    ordered_rows = sorted(
        rows,
        key=lambda row: (
            0 if row["persona_id"] == persona_id else 1,
            0 if _query_hit(query, str(row["text"])) else 1,
            str(row["created_at"]),
            str(row["id"]),
        ),
    )[:limit]
    citations = [
        {
            "source_table": "wiki_claim",
            "source_id": str(row["id"]),
            "title": str(row["claim_type"]),
            "quote": str(row["evidence_quote"] or row["text"]),
            "persona_id": str(row["persona_id"]),
        }
        for row in ordered_rows
    ]
    return KnowledgeContext(
        text="\n".join(str(row["text"]) for row in ordered_rows),
        citations=citations,
    )


def retrieve_style_examples_for_chat(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    query: str,
    limit: int = 8,
) -> list[dict]:
    rows = connection.execute(
        """
        select id, content, metadata_json, created_at
        from style_example
        where persona_id = ?
        order by created_at desc, id desc
        limit 200
        """,
        (persona_id,),
    ).fetchall()
    query_tokens = _style_tokens(query)
    scored: list[tuple[float, dict]] = []
    for row in rows:
        metadata = _safe_json_object(row["metadata_json"])
        previous_message = str(metadata.get("previous_message") or "")
        target_reply = str(metadata.get("target_reply") or row["content"] or "")
        score = _style_similarity_score(query_tokens, query, previous_message, target_reply)
        scored.append(
            (
                score,
                {
                    "source_table": "style_example",
                    "source_id": str(row["id"]),
                    "content": str(row["content"]),
                    "previous_message": previous_message,
                    "target_reply": target_reply,
                    "scenario": metadata.get("scenario"),
                    "reply_length": metadata.get("reply_length"),
                    "punctuation": metadata.get("punctuation") if isinstance(metadata.get("punctuation"), dict) else {},
                    "sentence_shape": metadata.get("sentence_shape") if isinstance(metadata.get("sentence_shape"), dict) else {},
                    "score": score,
                },
            )
        )
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item for _, item in scored[:limit]]


def _indexable_rows(connection: sqlite3.Connection, persona_id: str) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for row in connection.execute(
        """
        select id, content
        from wiki_entry
        where persona_id = ? and status = 'confirmed'
        order by created_at, id
        """,
        (persona_id,),
    ):
        rows.append(("wiki", "wiki_entry", row["id"], row["content"]))
    for row in connection.execute(
        """
        select id, text, evidence_quote
        from wiki_claim
        where persona_id = ? and status = 'confirmed'
        order by created_at, id
        """,
        (persona_id,),
    ):
        rows.append(("knowledge", "wiki_claim", row["id"], row["evidence_quote"] or row["text"]))
    for row in connection.execute(
        """
        select id, content
        from style_example
        where persona_id = ?
        order by created_at, id
        """,
        (persona_id,),
    ):
        rows.append(("style", "style_example", row["id"], row["content"]))
    return rows


def _vector_candidate_rows(
    connection: sqlite3.Connection,
    persona_ids: list[str],
) -> list[sqlite3.Row]:
    placeholders = ",".join("?" for _ in persona_ids)
    return connection.execute(
        f"""
        select persona_id, source_table, source_id, embedding_model, embedding_json
        from vector_index_item
        where persona_id in ({placeholders}) and deleted_at is null
        order by persona_id, created_at, id
        """,
        tuple(persona_ids),
    ).fetchall()


def _vector_source_metadata(
    connection: sqlite3.Connection,
    *,
    source_table: str,
    source_id: str,
    index_persona_id: str,
    owner_persona_id: str,
    scope: str,
) -> dict | None:
    if source_table == "style_example":
        if index_persona_id != owner_persona_id:
            return None
        row = connection.execute(
            "select id, content from style_example where id = ? and persona_id = ?",
            (source_id, owner_persona_id),
        ).fetchone()
        if row is None:
            return None
        return {
            "source_table": "style_example",
            "source_id": str(row["id"]),
            "title": "style",
            "quote": str(row["content"]),
            "persona_id": owner_persona_id,
            "scope": "style",
        }

    if source_table == "wiki_claim":
        row = connection.execute(
            """
            select
                claim.id,
                claim.persona_id,
                claim.claim_type,
                claim.text,
                claim.evidence_quote,
                source.visibility,
                source.deleted_at
            from wiki_claim claim
            left join wiki_source source on source.id = claim.source_id
            where claim.id = ? and claim.status = 'confirmed'
            """,
            (source_id,),
        ).fetchone()
        if row is None:
            return None
        claim_persona_id = str(row["persona_id"])
        is_owner = claim_persona_id == owner_persona_id
        is_shared = row["visibility"] == "shared" and row["deleted_at"] is None
        if not is_owner and not (scope == "personal_shared" and is_shared):
            return None
        return {
            "source_table": "wiki_claim",
            "source_id": str(row["id"]),
            "title": str(row["claim_type"]),
            "quote": str(row["evidence_quote"] or row["text"]),
            "persona_id": claim_persona_id,
            "scope": "personal" if is_owner else "shared",
        }

    if source_table == "wiki_entry":
        if index_persona_id != owner_persona_id:
            return None
        row = connection.execute(
            """
            select id, title, content
            from wiki_entry
            where id = ? and persona_id = ? and status = 'confirmed'
            """,
            (source_id, owner_persona_id),
        ).fetchone()
        if row is None:
            return None
        return {
            "source_table": "wiki_entry",
            "source_id": str(row["id"]),
            "title": str(row["title"]),
            "quote": str(row["content"]),
            "persona_id": owner_persona_id,
            "scope": "personal",
        }

    return None


def _knowledge_scope_persona_ids(
    connection: sqlite3.Connection,
    persona_id: str,
    scope: str,
) -> list[str]:
    row = connection.execute("select id from persona where id = ?", (persona_id,)).fetchone()
    if row is None:
        return []
    if scope == "personal":
        return [persona_id]
    shared_rows = connection.execute(
        """
        select distinct persona_id
        from wiki_source
        where visibility = 'shared' and deleted_at is null and persona_id <> ?
        order by persona_id
        """,
        (persona_id,),
    ).fetchall()
    return [persona_id, *[str(shared["persona_id"]) for shared in shared_rows]]


def _knowledge_claim_rows(
    connection: sqlite3.Connection,
    persona_ids: list[str],
    *,
    owner_persona_id: str,
    limit: int,
) -> list[sqlite3.Row]:
    placeholders = ",".join("?" for _ in persona_ids)
    return connection.execute(
        f"""
        select
            claim.id,
            claim.persona_id,
            claim.source_id,
            claim.claim_type,
            claim.text,
            claim.evidence_quote,
            claim.created_at,
            source.visibility
        from wiki_claim claim
        left join wiki_source source on source.id = claim.source_id
        where claim.persona_id in ({placeholders})
          and claim.status = 'confirmed'
          and (
            claim.persona_id = ?
            or source.visibility = 'shared'
          )
          and (source.deleted_at is null or source.id is null)
        order by claim.persona_id, claim.created_at, claim.id
        limit ?
        """,
        (*persona_ids, owner_persona_id, limit * 2),
    ).fetchall()


def _query_hit(query: str, text: str) -> bool:
    query_tokens = set(re.findall(r"[\w\u4e00-\u9fff]+", query.lower()))
    if not query_tokens:
        return True
    text_lower = text.lower()
    return any(token in text_lower for token in query_tokens)


def _safe_json_object(value: object) -> dict:
    try:
        parsed = json.loads(str(value or "{}"))
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _style_tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\u4e00-\u9fff]+", text.lower()))


def _style_similarity_score(query_tokens: set[str], query: str, previous_message: str, target_reply: str) -> float:
    previous_tokens = _style_tokens(previous_message)
    target_tokens = _style_tokens(target_reply)
    score = 0.0
    if previous_message and query.strip() == previous_message.strip():
        score += 3.0
    if query_tokens and previous_tokens:
        score += len(query_tokens & previous_tokens) / max(len(query_tokens), 1)
    if query_tokens and target_tokens:
        score += 0.25 * len(query_tokens & target_tokens) / max(len(query_tokens), 1)
    return score


def _source_content(
    connection: sqlite3.Connection,
    source_table: str,
    source_id: str,
) -> str | None:
    if source_table == "wiki_entry":
        row = connection.execute("select content from wiki_entry where id = ?", (source_id,)).fetchone()
    elif source_table == "style_example":
        row = connection.execute("select content from style_example where id = ?", (source_id,)).fetchone()
    elif source_table == "wiki_claim":
        row = connection.execute("select text, evidence_quote from wiki_claim where id = ?", (source_id,)).fetchone()
        if row is not None:
            return str(row["evidence_quote"] or row["text"])
    else:
        return None
    return None if row is None else str(row["content"])


def _cosine(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)
