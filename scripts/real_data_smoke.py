from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from personaforge.db.schema import initialize_schema
from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.import_commit import ImportCommitRequest, commit_import
from personaforge.services.import_preview import build_import_preview


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an isolated real-data smoke test.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--target-sender-id", required=True)
    parser.add_argument("--persona-display-name", required=True)
    parser.add_argument("--authorization-note", required=True)
    args = parser.parse_args()

    input_path = Path(args.input)
    db_path = Path(args.database)
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)

    request = ImportCommitRequest(
        payload=payload,
        target_sender_id=args.target_sender_id,
        persona_display_name=args.persona_display_name,
        authorization_note=args.authorization_note,
    )
    first = commit_import(connection, request)
    second = commit_import(connection, request)

    target_messages = connection.execute(
        "select count(*) from message where is_target = 1"
    ).fetchone()[0]
    message_types = {
        row["message_type"]: row["count"]
        for row in connection.execute(
            """
            select message_type, count(*) as count
            from message
            group by message_type
            order by message_type
            """
        ).fetchall()
    }
    connection.close()

    print(f"input_path={input_path}")
    print(f"database_path={db_path}")
    print(f"preview_total_messages={preview.total_messages}")
    print(f"preview_unique_senders={len(preview.sender_stats)}")
    print(f"preview_message_types={preview.message_type_stats}")
    print(f"first_inserted_messages={first.inserted_messages}")
    print(f"second_inserted_messages={second.inserted_messages}")
    print(f"second_skipped_duplicates={second.skipped_duplicates}")
    print(f"target_messages={target_messages}")
    print(f"stored_message_types={message_types}")


if __name__ == "__main__":
    main()
