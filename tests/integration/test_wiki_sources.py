import sqlite3

import pytest

from personaforge.db.schema import initialize_schema
from personaforge.services.wiki import ingest_wiki_source


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    return connection


def test_ingest_markdown_txt_and_manual_sources() -> None:
    connection = create_connection()

    md_id = ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="markdown",
        filename="profile.md",
        content=b"# Alice\nLikes tea.",
    )
    txt_id = ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="txt",
        filename="notes.txt",
        content=b"Alice lives in Hangzhou.",
    )
    manual_id = ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="manual",
        filename=None,
        content="Alice dislikes spoilers.",
    )

    assert {md_id, txt_id, manual_id}
    assert connection.execute("select count(*) from wiki_source").fetchone()[0] == 3


def test_ingest_pdf_extracts_text() -> None:
    connection = create_connection()
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<<>>endobj\n"
        b"2 0 obj<< /Length 44 >>stream\nBT /F1 12 Tf 72 720 Td (Alice likes jazz.) Tj ET\nendstream endobj\n"
        b"trailer<<>>\n%%EOF"
    )

    source_id = ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="pdf",
        filename="profile.pdf",
        content=minimal_pdf,
    )
    row = connection.execute("select content_text from wiki_source where id = ?", (source_id,)).fetchone()

    assert "Alice" in row["content_text"]


def test_ingest_pdf_rejects_encrypted_pdf() -> None:
    connection = create_connection()

    encrypted_pdf = b"%PDF-1.4\n1 0 obj<< /Encrypt 2 0 R >>endobj\ntrailer<<>>\n%%EOF"

    with pytest.raises(ValueError, match="encrypted"):
        ingest_wiki_source(
            connection,
            persona_id="p1",
            source_type="pdf",
            filename="locked.pdf",
            content=encrypted_pdf,
        )
