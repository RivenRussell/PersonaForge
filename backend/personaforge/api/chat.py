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
    assemble_chat_context,
    get_chat_http_client,
    get_chat_provider,
)
from personaforge.services.embeddings import OpenAICompatibleEmbeddingProvider
from personaforge.services.hybrid_enhancement import HybridEnhancer, run_hybrid_generation
from personaforge.services.retrieval import (
    EmbeddingProvider,
    HashingEmbeddingProvider,
    KnowledgeContext,
    retrieve_knowledge_context,
    retrieve_style_examples_for_chat,
    retrieve_vector_chat_context,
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
    persona_id = _get_optional_persona_id(connection, request.persona_id)
    session_id = f"chat_session_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    connection.execute(
        """
        insert into chat_session(id, persona_id, provider_id, title, knowledge_scope, created_at, updated_at)
        values(?, ?, null, ?, ?, ?, ?)
        """,
        (session_id, persona_id, request.title, request.knowledge_scope, now, now),
    )
    connection.commit()
    return ChatSessionResponse(session_id=session_id, knowledge_scope=request.knowledge_scope)


@router.post("/sessions/{session_id}/messages")
def send_chat_message(
    session_id: str,
    request: ChatMessageCreate,
    connection: sqlite3.Connection = Depends(get_connection),
    provider: ChatProvider | None = Depends(get_chat_provider),
    chat_http_client: httpx.Client | None = Depends(get_chat_http_client),
) -> ChatAnswer:
    session = connection.execute(
        "select id, persona_id, knowledge_scope from chat_session where id = ?",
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
    chat_context = _chat_context(
        connection,
        str(persona_id),
        query=request.content,
        knowledge_scope=request.knowledge_scope or str(session["knowledge_scope"]),
        limit=retrieval_limit,
        embedding_provider=_get_embedding_provider(active_provider),
    )
    citations = chat_context.citations
    style_examples = retrieve_style_examples_for_chat(
        connection,
        persona_id=str(persona_id),
        query=request.content,
        limit=8,
    )
    assembled_context = assemble_chat_context(
        persona_name=_persona_display_name(connection, persona_id),
        user_message=request.content,
        wiki_claims=citations,
        style_examples=style_examples,
        recent_messages=_recent_history(connection, session_id, limit=history_limit),
        context_mode=request.context_mode,
    )
    provider_messages = assembled_context.messages
    try:
        if Settings().hybrid_enhancement_enabled:
            provider_response = run_hybrid_generation(
                enhancer=HybridEnhancer(enabled=True),
                provider=provider,
                user_message=request.content,
                retrieved_candidates=[
                    {"text": str(citation.get("quote", "")), "score": 1.0}
                    for citation in citations
                ],
                style_examples=style_examples,
                base_messages=provider_messages[:-1],
            )
            answer = provider_response.answer
            metadata = dict(provider_response.metadata)
        else:
            raw_provider_response = provider.chat(provider_messages)
            answer = str(raw_provider_response.get("answer", ""))
            metadata = dict(raw_provider_response.get("metadata", {}))
    except ChatProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    metadata.setdefault("provider_type", provider.provider_type)
    metadata.update(_retrieval_metadata(chat_context))
    metadata["style_examples_used"] = len(style_examples)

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


def _get_optional_persona_id(
    connection: sqlite3.Connection,
    persona_id: str | None,
) -> str | None:
    if persona_id is not None:
        row = connection.execute("select id from persona where id = ?", (persona_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Persona not found.")
        return str(row["id"])

    rows = connection.execute(
        "select id from persona order by created_at, id limit 2"
    ).fetchall()
    if not rows:
        return None
    if len(rows) > 1:
        raise HTTPException(status_code=409, detail="存在多个人物画像，请提供 persona_id。")
    return str(rows[0]["id"])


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


def _chat_context(
    connection: sqlite3.Connection,
    persona_id: str,
    *,
    query: str,
    knowledge_scope: str,
    limit: int,
    embedding_provider: EmbeddingProvider | None,
) -> KnowledgeContext:
    if embedding_provider is not None:
        try:
            vector_context = retrieve_vector_chat_context(
                connection,
                persona_id=persona_id,
                query=query,
                scope=knowledge_scope,
                embedding_provider=embedding_provider,
                limit=limit,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid knowledge scope.") from exc
        if vector_context.citations:
            return vector_context
    try:
        retrieval = retrieve_knowledge_context(
            connection,
            persona_id=persona_id,
            query=query,
            scope=knowledge_scope,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid knowledge scope.") from exc
    if not retrieval.citations:
        return KnowledgeContext(
            text="",
            citations=[],
            needs_rebuild=embedding_provider is not None,
            embedding_model=None if embedding_provider is None else embedding_provider.model,
            retrieval_mode="none",
        )
    citations = [
        {
            "source_table": citation["source_table"],
            "source_id": citation["source_id"],
            "title": citation.get("title"),
            "quote": citation.get("quote"),
            "scope": "personal" if citation.get("persona_id") == persona_id else "shared",
        }
        for citation in retrieval.citations
    ]
    return KnowledgeContext(
        text=retrieval.text,
        citations=citations,
        needs_rebuild=embedding_provider is not None,
        embedding_model=None if embedding_provider is None else embedding_provider.model,
        retrieval_mode="fallback_sql",
    )


def _retrieval_metadata(context: KnowledgeContext) -> dict:
    return {
        "retrieval_mode": context.retrieval_mode,
        "embedding_model": context.embedding_model,
        "style_examples_used": sum(1 for citation in context.citations if citation.get("source_table") == "style_example"),
        "knowledge_items_used": sum(
            1 for citation in context.citations if citation.get("source_table") in {"wiki_claim", "wiki_entry"}
        ),
        "needs_rebuild": context.needs_rebuild,
    }


def _system_prompt(
    connection: sqlite3.Connection,
    persona_id: str | None,
    citations: list[dict],
    *,
    context_mode: str,
) -> str:
    persona_name = _persona_display_name(connection, persona_id)
    context_instruction = (
        "增强上下文模式已启用：可以使用更多检索片段和最近对话来保持风格连续，但不要把它当作完整聊天记录。"
        if context_mode == "enhanced"
        else "隐私优先模式已启用：只使用有限检索片段和最近对话。"
    )
    return (
        "你是 PersonaForge 中的本地 AI 模拟对话系统。\n"
        f"当前模拟对象：{persona_name}。\n"
        "回答时要优先贴近该人物的已授权画像、语言习惯和风格样例；"
        "不要自称 OpenAI、DeepSeek、语言模型或原生 AI 助手，除非用户明确询问系统边界。\n"
        "如果用户询问模型身份，请说明这是 PersonaForge 的 AI 模拟对话，并保持所选人物的语气边界。\n"
        "不得把没有来源的内容当作确定事实；涉及隐私、违法、医疗或金融风险时降低拟真程度并保持边界。\n"
        f"{context_instruction}\n"
        f"{_style_summary(connection, persona_id, citations)}\n"
        f"Source snippets:\n{_citation_snippets(citations)}"
    )


def _persona_display_name(connection: sqlite3.Connection, persona_id: str | None) -> str:
    if persona_id is None:
        return "未选择人物"
    row = connection.execute(
        "select display_name, label from persona where id = ?",
        (persona_id,),
    ).fetchone()
    if row is None:
        return str(persona_id)
    return str(row["display_name"] or row["label"] or persona_id)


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
    style_examples = [*_retrieved_style_examples(citations or []), *_style_examples(connection, persona_id)]
    if style_examples:
        lines.append("Retrieved style examples:\n" + "\n".join(style_examples[:5]))
    return "\n".join(lines)


def _style_examples(connection: sqlite3.Connection, persona_id: str | None, *, limit: int = 5) -> list[str]:
    if persona_id is None:
        return []
    rows = connection.execute(
        """
        select content
        from style_example
        where persona_id = ?
        order by created_at desc, id desc
        limit ?
        """,
        (persona_id, limit),
    ).fetchall()
    return [str(row["content"]).strip() for row in rows if str(row["content"]).strip()]


def _style_examples_for_generation(
    connection: sqlite3.Connection,
    persona_id: str | None,
    citations: list[dict],
) -> list[dict]:
    examples = [{"content": example} for example in _retrieved_style_examples(citations)]
    examples.extend({"content": example} for example in _style_examples(connection, persona_id))
    return examples[:5]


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
