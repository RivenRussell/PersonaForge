from datetime import UTC, datetime
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import re
import sqlite3
from uuid import uuid4

from pypdf import PdfReader


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_EXTRACTED_TEXT_BYTES = 2 * 1024 * 1024
VALID_SOURCE_TYPES = {"markdown", "txt", "pdf", "manual"}


@dataclass(frozen=True)
class WikiRebuildResult:
    confirmed_count: int
    pending_count: int
    conflict_count: int
    skipped_duplicate_count: int
    source_count: int


@dataclass(frozen=True)
class WikiSourceSummary:
    id: str
    source_type: str
    filename: str | None
    created_at: str
    entry_count: int


def ingest_wiki_source(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    source_type: str,
    filename: str | None,
    content: bytes | str,
) -> str:
    if source_type not in VALID_SOURCE_TYPES:
        raise ValueError("unsupported source type")
    _validate_filename(filename)
    _validate_source_extension(source_type, filename)

    raw_content = content.encode("utf-8") if isinstance(content, str) else content
    if not raw_content:
        raise ValueError("empty content")
    if len(raw_content) > MAX_UPLOAD_BYTES:
        raise ValueError("oversized content")

    if source_type == "manual":
        content_text = content if isinstance(content, str) else raw_content.decode("utf-8")
    elif source_type in {"markdown", "txt"}:
        content_text = raw_content.decode("utf-8")
    else:
        content_text = _extract_pdf_text(raw_content)

    if not content_text.strip():
        raise ValueError("empty content")

    source_id = f"wiki_source_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    metadata = {
        "filename": filename,
        "source_type": source_type,
        "content_bytes": len(raw_content),
    }
    connection.execute(
        """
        insert into wiki_source(
            id,
            persona_id,
            source_type,
            filename,
            content_text,
            metadata_json,
            created_at,
            deleted_at
        )
        values(?, ?, ?, ?, ?, ?, ?, null)
        """,
        (
            source_id,
            persona_id,
            source_type,
            filename,
            content_text,
            json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
            now,
        ),
    )
    connection.commit()
    return source_id


def list_wiki_sources(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
) -> list[WikiSourceSummary]:
    rows = connection.execute(
        """
        select
            source.id,
            source.source_type,
            source.filename,
            source.created_at,
            count(entry_source.wiki_entry_id) as entry_count
        from wiki_source source
        left join wiki_entry_source entry_source on entry_source.wiki_source_id = source.id
        where source.persona_id = ? and source.deleted_at is null
        group by source.id, source.source_type, source.filename, source.created_at
        order by source.created_at, source.id
        """,
        (persona_id,),
    ).fetchall()
    return [
        WikiSourceSummary(
            id=row["id"],
            source_type=row["source_type"],
            filename=row["filename"],
            created_at=row["created_at"],
            entry_count=int(row["entry_count"]),
        )
        for row in rows
    ]


def delete_wiki_source(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    source_id: str,
) -> None:
    row = connection.execute(
        "select id from wiki_source where id = ? and persona_id = ? and deleted_at is null",
        (source_id, persona_id),
    ).fetchone()
    if row is None:
        raise ValueError("wiki source not found")
    entry_rows = connection.execute(
        "select wiki_entry_id from wiki_entry_source where wiki_source_id = ?",
        (source_id,),
    ).fetchall()
    entry_ids = [entry["wiki_entry_id"] for entry in entry_rows]
    now = datetime.now(tz=UTC).isoformat()
    connection.execute(
        "update wiki_source set deleted_at = ? where id = ? and persona_id = ?",
        (now, source_id, persona_id),
    )
    connection.execute(
        "delete from wiki_entry_source where wiki_source_id = ?",
        (source_id,),
    )
    for entry_id in entry_ids:
        remaining = connection.execute(
            "select 1 from wiki_entry_source where wiki_entry_id = ? limit 1",
            (entry_id,),
        ).fetchone()
        if remaining is None:
            delete_wiki_entry(connection, persona_id=persona_id, entry_id=entry_id, commit=False)
    connection.commit()


def update_wiki_entry_status(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    entry_id: str,
    status: str,
) -> None:
    if status not in {"pending", "confirmed"}:
        raise ValueError("unsupported wiki entry status")
    now = datetime.now(tz=UTC).isoformat()
    cursor = connection.execute(
        """
        update wiki_entry
        set status = ?, updated_at = ?
        where id = ? and persona_id = ?
        """,
        (status, now, entry_id, persona_id),
    )
    if cursor.rowcount == 0:
        raise ValueError("wiki entry not found")
    connection.execute(
        "delete from vector_index_item where source_table = 'wiki_entry' and source_id = ?",
        (entry_id,),
    )
    connection.commit()


def delete_wiki_entry(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    entry_id: str,
    commit: bool = True,
) -> None:
    cursor = connection.execute(
        "delete from wiki_entry where id = ? and persona_id = ?",
        (entry_id, persona_id),
    )
    if cursor.rowcount == 0:
        raise ValueError("wiki entry not found")
    connection.execute(
        "delete from vector_index_item where source_table = 'wiki_entry' and source_id = ?",
        (entry_id,),
    )
    if commit:
        connection.commit()


def _validate_filename(filename: str | None) -> None:
    if filename is None:
        return
    if len(filename) > 160:
        raise ValueError("invalid filename")
    if ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError("invalid filename")
    if any(ord(character) < 32 for character in filename):
        raise ValueError("invalid filename")


def _validate_source_extension(source_type: str, filename: str | None) -> None:
    if filename is None or source_type == "manual":
        return
    lower_name = filename.lower()
    valid_extensions = {
        "markdown": (".md", ".markdown"),
        "txt": (".txt",),
        "pdf": (".pdf",),
    }
    if not lower_name.endswith(valid_extensions.get(source_type, ())):
        raise ValueError("invalid file extension")


def _extract_pdf_text(content: bytes) -> str:
    if b"/Encrypt" in content:
        raise ValueError("encrypted PDF is not supported")
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise ValueError("encrypted PDF is not supported")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError("PDF page limit exceeded")

        parts: list[str] = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
            if len("\n".join(parts).encode("utf-8")) > MAX_EXTRACTED_TEXT_BYTES:
                raise ValueError("PDF text limit exceeded")
        text = "\n".join(parts).strip()
    except ValueError:
        raise
    except Exception:
        text = _extract_literal_pdf_text(content)

    if not text:
        raise ValueError("PDF parse failure")
    return text


def _extract_literal_pdf_text(content: bytes) -> str:
    decoded = content.decode("latin-1", errors="ignore")
    matches = re.findall(r"\(([^()]*)\)\s*Tj", decoded)
    return "\n".join(matches).strip()


def rebuild_wiki_entries(connection: sqlite3.Connection, persona_id: str) -> WikiRebuildResult:
    persona = connection.execute(
        "select display_name, target_sender_id from persona where id = ?",
        (persona_id,),
    ).fetchone()
    if persona is None:
        raise ValueError("persona not found")

    labels = {
        label.lower()
        for label in (persona["display_name"], persona["target_sender_id"])
        if label
    }
    sources = connection.execute(
        """
        select id, content_text
        from wiki_source
        where persona_id = ? and deleted_at is null
        order by created_at, id
        """,
        (persona_id,),
    ).fetchall()

    confirmed = 0
    pending = 0
    conflict = 0
    skipped = 0
    locations_by_subject: dict[str, str] = {}

    for source in sources:
        for sentence in _split_sentences(source["content_text"]):
            if not _mentions_label(sentence, labels):
                continue
            status = _entry_status(sentence)
            location = _extract_lives_in_location(sentence)
            if location is not None:
                previous = locations_by_subject.get("lives_in")
                if previous is not None and previous.lower() != location.lower():
                    status = "conflict"
                locations_by_subject["lives_in"] = location

            entry_id = _entry_id(persona_id, sentence)
            if _entry_exists(connection, entry_id):
                _ensure_entry_source(
                    connection,
                    entry_id=entry_id,
                    source_id=source["id"],
                    sentence=sentence,
                )
                skipped += 1
                continue
            entry_type = _classify_entry_type(sentence)
            now = datetime.now(tz=UTC).isoformat()
            connection.execute(
                """
                insert into wiki_entry(
                    id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at
                )
                values(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    persona_id,
                    entry_type,
                    status,
                    _entry_title(sentence),
                    sentence,
                    0.5 if status == "pending" else 1.0,
                    now,
                    now,
                ),
            )
            _ensure_entry_source(
                connection,
                entry_id=entry_id,
                source_id=source["id"],
                sentence=sentence,
            )
            if status == "confirmed":
                confirmed += 1
            elif status == "pending":
                pending += 1
            else:
                conflict += 1

    connection.commit()
    return WikiRebuildResult(
        confirmed_count=confirmed,
        pending_count=pending,
        conflict_count=conflict,
        skipped_duplicate_count=skipped,
        source_count=len(sources),
    )


def _split_sentences(text: str) -> list[str]:
    return [
        match.group(0).strip()
        for match in re.finditer(r"[^.!?]+[.!?]", text)
        if match.group(0).strip()
    ]


def _mentions_label(sentence: str, labels: set[str]) -> bool:
    lowered = sentence.lower()
    return any(label in lowered for label in labels)


def _entry_status(sentence: str) -> str:
    lowered = sentence.lower()
    if any(marker in lowered for marker in ("maybe", "可能", "seems", "疑似")):
        return "pending"
    return "confirmed"


def _classify_entry_type(sentence: str) -> str:
    lowered = sentence.lower()
    if any(keyword in lowered for keyword in ("does not discuss", "private", "boundary", "不讨论", "隐私", "边界")):
        return "boundary"
    if any(keyword in lowered for keyword in ("met", "friend", "partner", "colleague", "认识", "朋友", "同事")):
        return "relationship"
    if re.search(r"\b\d{4}-\d{2}-\d{2}\b|\bin \d{4}\b|\bon \d{4}-\d{2}-\d{2}\b", lowered):
        return "timeline"
    if any(keyword in lowered for keyword in ("thinks", "believes", "prefers", "认为", "观点")):
        return "opinion"
    if any(keyword in lowered for keyword in ("likes", "喜欢", "dislikes", "讨厌")):
        return "preference"
    if any(keyword in lowered for keyword in ("lives in", "住在", "works as", "职业")):
        return "fact"
    if "时间线" in lowered:
        return "timeline"
    return "note"


def _extract_lives_in_location(sentence: str) -> str | None:
    match = re.search(r"\blives in\s+([^.!?]+)", sentence, flags=re.IGNORECASE)
    if match is None:
        return None
    return match.group(1).strip()


def _entry_title(sentence: str) -> str:
    title = sentence.strip()
    return title[:80]


def _entry_id(persona_id: str, sentence: str) -> str:
    digest = sha256(f"{persona_id}\n{sentence}".encode("utf-8")).hexdigest()[:32]
    return f"wiki_entry_{digest}"


def _entry_exists(connection: sqlite3.Connection, entry_id: str) -> bool:
    row = connection.execute("select 1 from wiki_entry where id = ?", (entry_id,)).fetchone()
    return row is not None


def _ensure_entry_source(
    connection: sqlite3.Connection,
    *,
    entry_id: str,
    source_id: str,
    sentence: str,
) -> None:
    connection.execute(
        """
        insert or ignore into wiki_entry_source(wiki_entry_id, wiki_source_id, quote, location_json)
        values(?, ?, ?, ?)
        """,
        (
            entry_id,
            source_id,
            sentence,
            json.dumps({"sentence": sentence}, ensure_ascii=False, separators=(",", ":")),
        ),
    )
