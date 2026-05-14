from datetime import UTC, datetime
import json
import sqlite3
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
import httpx

from personaforge.db.sqlite import get_connection
from personaforge.core.config import Settings
from personaforge.schemas.chat import ChatAnswer, ChatMessageCreate, ChatSessionCreate, ChatSessionResponse
from personaforge.services.chat import (
    ChatProvider,
    ChatProviderError,
    OpenAICompatibleChatProvider,
    get_chat_http_client,
    get_chat_provider,
)
from personaforge.services.embeddings import EmbeddingProviderError, OpenAICompatibleEmbeddingProvider
from personaforge.services.retrieval import (
    EmbeddingProvider,
    HashingEmbeddingProvider,
    retrieve_context,
)


router = APIRouter(prefix="/api/chat", tags=["chat"])

CONTEXT_LIMITS = {
    "privacy": {"retrieval": 6, "history": 6},
    "enhanced": {"retrieval": 20, "history": 12},
}


@router.post("/sessions")
def create_chat_session(
    request: ChatSessionCreate,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ChatSessionResponse:
    persona_id = _get_optional_persona_id(connection)
    session_id = f"chat_session_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    connection.execute(
        """
        insert into chat_session(id, persona_id, provider_id, title, created_at, updated_at)
        values(?, ?, null, ?, ?, ?)
        """,
        (session_id, persona_id, request.title, now, now),
    )
    connection.commit()
    return ChatSessionResponse(session_id=session_id)


@router.post("/sessions/{session_id}/messages")
def send_chat_message(
    session_id: str,
    request: ChatMessageCreate,
    connection: sqlite3.Connection = Depends(get_connection),
    provider: ChatProvider | None = Depends(get_chat_provider),
    chat_http_client: httpx.Client | None = Depends(get_chat_http_client),
) -> ChatAnswer:
    session = connection.execute(
        "select id, persona_id from chat_session where id = ?",
        (session_id,),
    ).fetchone()
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    active_provider = _get_active_provider(connection)
    if provider is None:
        if active_provider is None:
            raise HTTPException(status_code=409, detail="Configure an active provider before chatting.")
        if Settings().test_mode:
            from personaforge.services.chat import ConfiguredMockChatProvider

            provider = ConfiguredMockChatProvider(
                provider_type="mock",
                model=str(active_provider["chat_model"]),
            )
        else:
            provider = OpenAICompatibleChatProvider(
                provider_type=str(active_provider["provider_type"]),
                base_url=str(active_provider["base_url"]),
                api_key=active_provider["api_key"],
                model=str(active_provider["chat_model"]),
                timeout_seconds=int(active_provider["timeout_seconds"]),
                client=chat_http_client,
            )

    persona_id = session["persona_id"]
    retrieval_limit = request.retrieval_limit or CONTEXT_LIMITS[request.context_mode]["retrieval"]
    history_limit = (
        CONTEXT_LIMITS[request.context_mode]["history"]
        if request.history_limit is None
        else request.history_limit
    )
    try:
        citations = _chat_citations(
            connection,
            persona_id,
            query=request.content,
            embedding_provider=_get_embedding_provider(active_provider),
            limit=retrieval_limit,
        )
    except EmbeddingProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    provider_messages = [
        {
            "role": "system",
            "content": _system_prompt(connection, persona_id, citations, context_mode=request.context_mode),
        },
        *_recent_history(connection, session_id, limit=history_limit),
        {"role": "user", "content": request.content},
    ]
    try:
        provider_response = provider.chat(provider_messages)
    except ChatProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    answer = str(provider_response.get("answer", ""))
    metadata = dict(provider_response.get("metadata", {}))
    metadata.setdefault("provider_type", provider.provider_type)

    now = datetime.now(tz=UTC).isoformat()
    connection.execute(
        """
        insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at)
        values(?, ?, 'user', ?, '[]', '{}', ?)
        """,
        (f"chat_message_{uuid4().hex}", session_id, request.content, now),
    )
    connection.execute(
        """
        insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at)
        values(?, ?, 'assistant', ?, ?, ?, ?)
        """,
        (
            f"chat_message_{uuid4().hex}",
            session_id,
            answer,
            json.dumps(citations, ensure_ascii=False, separators=(",", ":")),
            json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
            now,
        ),
    )
    connection.execute(
        "update chat_session set updated_at = ? where id = ?",
        (now, session_id),
    )
    connection.commit()
    return ChatAnswer(answer=answer, citations=citations, model_metadata=metadata)


def _get_optional_persona_id(connection: sqlite3.Connection) -> str | None:
    row = connection.execute("select id from persona order by created_at limit 1").fetchone()
    return None if row is None else str(row["id"])


def _get_active_provider(connection: sqlite3.Connection) -> sqlite3.Row | None:
    return connection.execute(
        """
        select
            id,
            provider_type,
            base_url,
            api_key,
            chat_model,
            embedding_model,
            timeout_seconds,
            embedding_provider_type,
            embedding_base_url,
            embedding_api_key
        from model_provider
        where is_active = 1
        limit 1
        """
    ).fetchone()


def _chat_citations(
    connection: sqlite3.Connection,
    persona_id: str | None,
    *,
    query: str,
    embedding_provider: EmbeddingProvider | None,
    limit: int,
) -> list[dict]:
    if persona_id is None or embedding_provider is None:
        return []
    retrieval = retrieve_context(
        connection,
        persona_id=persona_id,
        query=query,
        embedding_provider=embedding_provider,
        limit=limit,
    )
    if retrieval.needs_rebuild:
        raise HTTPException(
            status_code=409,
            detail="Rebuild retrieval before chatting with this provider.",
        )
    return [
        {
            "source_table": result.source_table,
            "source_id": result.source_id,
            "quote": result.content,
        }
        for result in retrieval.results
    ]


def _system_prompt(
    connection: sqlite3.Connection,
    persona_id: str | None,
    citations: list[dict],
    *,
    context_mode: str,
) -> str:
    context_instruction = (
        "Enhanced context mode is enabled: use the broader retrieved context and recent "
        "conversation for better style continuity, but do not treat it as a full chat "
        "history, do not impersonate the real person, and do not assert unsupported facts."
        if context_mode == "enhanced"
        else "Privacy context mode is enabled: use only the limited retrieved snippets and recent conversation."
    )
    return (
        "This is an AI simulation. Do not invent confirmed facts without "
        "source context. Reduce persona imitation for privacy, illegal, "
        "medical, or financial topics.\n"
        f"{context_instruction}\n"
        f"{_style_summary(connection, persona_id, citations)}\n"
        f"Source snippets:\n{_citation_snippets(citations)}"
    )


def _style_summary(
    connection: sqlite3.Connection,
    persona_id: str | None,
    citations: list[dict] | None = None,
) -> str:
    if persona_id is None:
        return "Style profile: unavailable."
    row = connection.execute(
        """
        select profile_json
        from style_profile
        where persona_id = ?
        order by created_at desc
        limit 1
        """,
        (persona_id,),
    ).fetchone()
    if row is None:
        return "Style profile: unavailable."
    try:
        profile = json.loads(row["profile_json"])
    except (TypeError, ValueError):
        return "Style profile: unavailable."
    lines = [
        "Style profile:",
        f"Average reply length: {float(profile.get('average_length', 0)):.1f}",
        f"Short reply ratio: {float(profile.get('short_reply_ratio', 0)):.2f}",
    ]
    expressions = _profile_list(profile.get("common_expressions"))
    repeated = _profile_list(profile.get("top_repeated_phrases"))
    common = _unique_prompt_values([*expressions, *repeated], limit=8)
    if common:
        lines.append("Common expressions: " + ", ".join(common))
    endings = _profile_list(profile.get("common_endings"))
    if endings:
        lines.append("Common endings: " + ", ".join(endings[:5]))
    punctuation = profile.get("punctuation")
    if isinstance(punctuation, dict) and punctuation:
        used_punctuation = {str(mark): count for mark, count in punctuation.items() if count}
        if used_punctuation:
            lines.append("Punctuation habits: " + json.dumps(used_punctuation, ensure_ascii=False))
    refusals = _profile_list(profile.get("refusal_examples"))
    if refusals:
        lines.append("Refusal examples: " + " | ".join(refusals[:3]))
    style_examples = _retrieved_style_examples(citations or [])
    if style_examples:
        lines.append("Retrieved style examples:\n" + "\n".join(style_examples[:5]))
    return "\n".join(lines)


def _profile_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]


def _unique_prompt_values(values: list[str], *, limit: int) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
        if len(result) >= limit:
            break
    return result


def _retrieved_style_examples(citations: list[dict]) -> list[str]:
    return [
        str(citation.get("quote", "")).strip()
        for citation in citations
        if citation.get("source_table") == "style_example"
        and str(citation.get("quote", "")).strip()
    ]


def _citation_snippets(citations: list[dict]) -> str:
    snippets = [
        str(citation.get("quote", "")).strip()
        for citation in citations
        if str(citation.get("quote", "")).strip()
    ]
    return "\n".join(snippets)


def _recent_history(
    connection: sqlite3.Connection,
    session_id: str,
    *,
    limit: int,
) -> list[dict[str, str]]:
    rows = connection.execute(
        """
        select role, content
        from chat_message
        where session_id = ? and role in ('user', 'assistant')
        order by created_at desc, rowid desc
        limit ?
        """,
        (session_id, limit),
    ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def _get_embedding_provider(active_provider: sqlite3.Row | None) -> EmbeddingProvider | None:
    if active_provider is None:
        return None
    if active_provider["embedding_provider_type"] == "cloud":
        if not active_provider["embedding_base_url"] or not active_provider["embedding_api_key"]:
            raise HTTPException(status_code=409, detail="Configure a cloud embedding provider first.")
        return OpenAICompatibleEmbeddingProvider(
            base_url=active_provider["embedding_base_url"],
            api_key=active_provider["embedding_api_key"],
            model=active_provider["embedding_model"],
            timeout_seconds=active_provider["timeout_seconds"],
        )
    return HashingEmbeddingProvider(model=active_provider["embedding_model"])
