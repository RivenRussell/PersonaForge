from dataclasses import dataclass
from datetime import UTC, datetime
import json
import re
import sqlite3
from uuid import uuid4


@dataclass(frozen=True)
class KnowledgeCompileResult:
    created_claim_count: int
    skipped_duplicate_count: int


def compile_source_to_claims(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    source_id: str,
) -> KnowledgeCompileResult:
    source = connection.execute(
        """
        select id, content_text
        from wiki_source
        where id = ? and persona_id = ? and deleted_at is null
        """,
        (source_id, persona_id),
    ).fetchone()
    if source is None:
        raise ValueError("source not found")

    created = 0
    skipped = 0
    now = datetime.now(tz=UTC).isoformat()
    for index, sentence in enumerate(_split_claims(str(source["content_text"]))):
        cursor = connection.execute(
            """
            insert or ignore into wiki_claim(
                id, persona_id, source_id, claim_type, status, text,
                subject_text, predicate, object_text, confidence,
                evidence_quote, location_json, created_at, updated_at
            )
            values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"claim_{uuid4().hex}",
                persona_id,
                source_id,
                _claim_type(sentence),
                _claim_status(sentence),
                sentence,
                _subject_text(sentence),
                _predicate(sentence),
                _object_text(sentence),
                0.5,
                sentence,
                json.dumps({"sentence_index": index}, ensure_ascii=False, separators=(",", ":")),
                now,
                now,
            ),
        )
        if cursor.rowcount == 1:
            created += 1
        else:
            skipped += 1
    connection.commit()
    return KnowledgeCompileResult(created_claim_count=created, skipped_duplicate_count=skipped)


def _split_claims(text: str) -> list[str]:
    claims = [match.group(0).strip() for match in re.finditer(r"[^.!?。！？]+[.!?。！？]", text)]
    if claims:
        return claims
    stripped = text.strip()
    return [stripped] if stripped else []


def _claim_status(sentence: str) -> str:
    lowered = sentence.lower()
    if "conflict" in lowered or "contradicts" in lowered or "冲突" in sentence:
        return "conflict"
    return "pending"


def _claim_type(sentence: str) -> str:
    lowered = sentence.lower()
    if any(word in lowered for word in ("likes", "dislikes", "prefers")):
        return "preference"
    if any(word in lowered for word in ("friend", "partner", "colleague")):
        return "relationship"
    if re.search(r"\b\d{4}\b", lowered):
        return "timeline"
    if any(word in lowered for word in ("thinks", "believes")):
        return "opinion"
    if any(word in lowered for word in ("private", "boundary")):
        return "boundary"
    if any(word in lowered for word in ("is", "lives", "works")):
        return "fact"
    return "note"


def _subject_text(sentence: str) -> str | None:
    parts = sentence.split(maxsplit=1)
    return parts[0].strip(" ,.!?。！？") if parts else None


def _predicate(sentence: str) -> str | None:
    parts = sentence.split()
    return parts[1].strip(" ,.!?。！？") if len(parts) > 1 else None


def _object_text(sentence: str) -> str | None:
    parts = sentence.split(maxsplit=2)
    return parts[2].strip(" ,.!?。！？") if len(parts) > 2 else None
