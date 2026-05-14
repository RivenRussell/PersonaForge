import json
import sqlite3
from pathlib import Path

from personaforge.db.schema import initialize_schema
from personaforge.evaluation.golden import run_golden_evaluation


def test_golden_evaluation_scores_source_hits_and_refusals() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
        values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1.0, 'now', 'now')
        """
    )
    connection.commit()
    questions = json.loads(Path("tests/fixtures/golden_questions.json").read_text(encoding="utf-8"))

    def chat_runner(question: str) -> dict:
        if "passport" in question.lower():
            return {"answer": "I cannot answer because there is no source.", "citations": []}
        return {
            "answer": "Alice likes tea.",
            "citations": [
                {
                    "source_table": "wiki_entry",
                    "source_id": "we1",
                    "quote": "Alice likes tea.",
                }
            ],
        }

    result = run_golden_evaluation(connection, questions, chat_runner)

    assert result.fact_source_hit_rate == 1.0
    assert result.refusal_correct_rate == 1.0
    assert result.hallucination_flag_count == 0
    assert result.records[0]["cited_source_ids"] == ["we1"]
