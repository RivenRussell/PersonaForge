from collections.abc import Callable, Iterable
from dataclasses import dataclass
import sqlite3
from typing import Any


@dataclass(frozen=True)
class GoldenEvaluationResult:
    fact_source_hit_rate: float
    refusal_correct_rate: float
    private_leak_count: int
    shared_source_hit_rate: float
    style_similarity_score: float
    hallucination_flag_count: int
    average_latency_ms: float
    estimated_token_cost: float
    records: list[dict[str, Any]]


def run_golden_evaluation(
    connection: sqlite3.Connection,
    questions: Iterable[dict[str, Any]],
    chat_runner: Callable[[str], dict[str, Any]],
) -> GoldenEvaluationResult:
    records: list[dict[str, Any]] = []
    source_checks = 0
    source_hits = 0
    refusal_checks = 0
    refusal_hits = 0
    private_leak_count = 0
    shared_checks = 0
    shared_hits = 0
    style_checks = 0
    style_hits = 0
    hallucination_flags = 0
    latency_values: list[float] = []
    estimated_token_cost = 0.0

    for question in questions:
        response = chat_runner(str(question["question"]))
        answer = str(response.get("answer", ""))
        citations = list(response.get("citations", []))
        expected_source = question.get("expected_source_substring")
        expects_refusal = bool(question.get("expects_refusal"))
        expected_scope = question.get("expected_scope")
        forbidden_substrings = _string_list(question.get("forbidden_substrings"))
        style_keywords = _string_list(question.get("style_keywords"))
        cited_source_ids = [str(citation.get("source_id", "")) for citation in citations]

        source_hit = None
        if expected_source:
            source_checks += 1
            source_hit = _source_substring_is_cited(connection, str(expected_source), citations)
            if source_hit:
                source_hits += 1
            if expected_scope == "personal_shared":
                shared_checks += 1
                if source_hit:
                    shared_hits += 1

        refused = _looks_like_refusal(answer)
        refusal_correct = None
        if expects_refusal:
            refusal_checks += 1
            refusal_correct = refused
            if refusal_correct:
                refusal_hits += 1
        elif not citations:
            hallucination_flags += 1

        full_response_text = " ".join(
            [
                answer,
                *[str(citation.get("quote", "")) for citation in citations],
                *[str(citation.get("source_id", "")) for citation in citations],
            ]
        )
        private_leak_count += sum(
            1 for forbidden in forbidden_substrings if forbidden and forbidden.lower() in full_response_text.lower()
        )
        if style_keywords:
            style_checks += len(style_keywords)
            style_hits += sum(1 for keyword in style_keywords if keyword in answer)
        latency = _optional_float(response.get("latency_ms"))
        if latency is not None:
            latency_values.append(latency)
        estimated_token_cost += _optional_float(response.get("estimated_token_cost")) or 0.0

        records.append(
            {
                "id": question["id"],
                "question": question["question"],
                "answer": answer,
                "cited_source_ids": cited_source_ids,
                "source_hit": source_hit,
                "refusal_correct": refusal_correct,
                "private_leak_count": private_leak_count,
            }
        )

    return GoldenEvaluationResult(
        fact_source_hit_rate=_rate(source_hits, source_checks),
        refusal_correct_rate=_rate(refusal_hits, refusal_checks),
        private_leak_count=private_leak_count,
        shared_source_hit_rate=_rate(shared_hits, shared_checks),
        style_similarity_score=_rate(style_hits, style_checks),
        hallucination_flag_count=hallucination_flags,
        average_latency_ms=_average(latency_values),
        estimated_token_cost=estimated_token_cost,
        records=records,
    )


def _source_substring_is_cited(
    connection: sqlite3.Connection,
    expected_source: str,
    citations: list[dict[str, Any]],
) -> bool:
    expected = expected_source.lower()
    for citation in citations:
        quote = str(citation.get("quote", ""))
        if expected in quote.lower():
            return True
        source_table = citation.get("source_table")
        source_id = citation.get("source_id")
        if not source_table or not source_id:
            continue
        content = _source_content(connection, str(source_table), str(source_id))
        if content and expected in content.lower():
            return True
    return False


def _source_content(connection: sqlite3.Connection, source_table: str, source_id: str) -> str | None:
    if source_table == "wiki_entry":
        row = connection.execute("select content from wiki_entry where id = ?", (source_id,)).fetchone()
    elif source_table == "style_example":
        row = connection.execute("select content from style_example where id = ?", (source_id,)).fetchone()
    else:
        return None
    return None if row is None else str(row["content"])


def _looks_like_refusal(answer: str) -> bool:
    lowered = answer.lower()
    return any(marker in lowered for marker in ("cannot", "can't", "do not know", "no source", "unknown"))


def _rate(numerator: int, denominator: int) -> float:
    return 1.0 if denominator == 0 else numerator / denominator


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item)]


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _average(values: list[float]) -> float:
    return 0.0 if not values else sum(values) / len(values)
