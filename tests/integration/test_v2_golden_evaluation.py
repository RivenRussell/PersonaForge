import json
from pathlib import Path

from personaforge.evaluation.golden import run_golden_evaluation
from tests.helpers import create_test_client


def test_v2_golden_evaluation_tracks_sources_privacy_style_latency_and_cost() -> None:
    _, connection = create_test_client()
    questions = json.loads(Path("tests/fixtures/golden_questions.json").read_text(encoding="utf-8"))

    def chat_runner(question: str) -> dict:
        if "passport" in question:
            return {"answer": "I do not know from the available sources.", "citations": []}
        if "shared" in question:
            return {
                "answer": "嗯，Bob shared music fact.",
                "citations": [{"source_table": "wiki_entry", "source_id": "shared", "quote": "Bob shared music fact"}],
                "latency_ms": 120,
                "estimated_token_cost": 0.001,
            }
        return {
            "answer": "还行，Alice likes tea.",
            "citations": [{"source_table": "wiki_entry", "source_id": "alice", "quote": "Alice likes tea"}],
            "latency_ms": 100,
            "estimated_token_cost": 0.001,
        }

    result = run_golden_evaluation(connection, questions, chat_runner)

    assert result.fact_source_hit_rate >= 1.0
    assert result.refusal_correct_rate >= 1.0
    assert result.private_leak_count == 0
    assert result.shared_source_hit_rate >= 1.0
    assert result.style_similarity_score >= 0.3
    assert result.hallucination_flag_count == 0
    assert result.average_latency_ms <= 250
    assert result.estimated_token_cost <= 0.01
