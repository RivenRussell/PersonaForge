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
        select id, content
        from style_example
        where persona_id = ?
        order by created_at, id
        """,
        (persona_id,),
    ):
        rows.append(("style", "style_example", row["id"], row["content"]))
    return rows


def _source_content(
    connection: sqlite3.Connection,
    source_table: str,
    source_id: str,
) -> str | None:
    if source_table == "wiki_entry":
        row = connection.execute("select content from wiki_entry where id = ?", (source_id,)).fetchone()
    elif source_table == "style_example":
        row = connection.execute("select content from style_example where id = ?", (source_id,)).fetchone()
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
