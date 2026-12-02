import json
import logging
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app.ai.orchestrator import ChatOrchestrator
from app.ai.providers import get_llm_provider
from app.ai.retrieval import RetrievedChunk, get_retriever
from app.ai.safety import assess_urgency
from app.api.dependencies import AppSettings, CurrentUser, DbSession, rate_limit, today_for
from app.api.schemas import (
    ChatMessageRequest,
    ConversationDetail,
    ConversationResponse,
    CreateConversationRequest,
    RenameConversationRequest,
)
from app.application.personalization import build_user_context
from app.application.tracking import load_state
from app.infrastructure.conversations import SqlAlchemyConversationRepository
from app.infrastructure.database import SessionLocal
from app.infrastructure.health import SqlAlchemyHealthRepository

logger = logging.getLogger("flowsaathi.chat")
router = APIRouter(prefix="/conversations", tags=["chat"])
DEFAULT_TITLE = "New conversation"


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _normalise_history(messages) -> list[dict[str, str]]:
    """Merge consecutive same-role turns (e.g. after a failed reply) so every provider accepts it."""
    history: list[dict[str, str]] = []
    for item in messages:
        if history and history[-1]["role"] == item.role:
            history[-1]["content"] += "\n" + item.content
        else:
            history.append({"role": item.role, "content": item.content})
    while history and history[0]["role"] != "user":
        history.pop(0)
    return history


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(user: CurrentUser, session: DbSession):
    return await SqlAlchemyConversationRepository(session).list_for_user(user.id)


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(body: CreateConversationRequest, user: CurrentUser, session: DbSession):
    conversation = await SqlAlchemyConversationRepository(session).create(user.id, body.title)
    await session.commit()
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: UUID, user: CurrentUser, session: DbSession):
    repo = SqlAlchemyConversationRepository(session)
    conversation = await repo.get_owned(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")
    messages = await repo.messages(conversation.id, limit=None)
    return {**ConversationResponse.model_validate(conversation).model_dump(), "messages": messages}


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def rename_conversation(
    conversation_id: UUID, body: RenameConversationRequest, user: CurrentUser, session: DbSession
):
    conversation = await SqlAlchemyConversationRepository(session).get_owned(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")
    conversation.title = body.title.strip()
    await session.commit()
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: UUID, user: CurrentUser, session: DbSession) -> Response:
    repo = SqlAlchemyConversationRepository(session)
    conversation = await repo.get_owned(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")
    await repo.delete(conversation)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{conversation_id}/messages", dependencies=[rate_limit("chat", 40, 60)])
async def send_message(
    conversation_id: UUID,
    body: ChatMessageRequest,
    user: CurrentUser,
    session: DbSession,
    settings: AppSettings,
) -> StreamingResponse:
    repo = SqlAlchemyConversationRepository(session)
    conversation = await repo.get_owned(conversation_id, user.id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")

    history = _normalise_history(await repo.messages(conversation.id))
    await repo.add_message(conversation.id, "user", body.content)
    if conversation.title == DEFAULT_TITLE:
        conversation.title = body.content[:60].strip() + ("…" if len(body.content) > 60 else "")
    await session.commit()
    title = conversation.title

    provider = get_llm_provider(settings)
    urgent = assess_urgency(body.content, settings).is_urgent

    # 1) Semantic retrieval (skipped when the answer will be a fixed safety message or no LLM).
    chunks: list[RetrievedChunk] = []
    if provider is not None and not urgent:
        try:
            chunks = await get_retriever().asearch(body.content, history)
        except Exception:
            logger.exception("retrieval_failed")  # fall back to "no sources" behaviour

    # 2) Optional personalisation from the user's own structured logs.
    user_context = None
    if provider is not None and not urgent and user.personalize_chat:
        try:
            today = today_for(user)
            health = SqlAlchemyHealthRepository(session)
            state = await load_state(health, user, today)
            recent = await health.logs_between(user.id, today - timedelta(days=7), today)
            symptoms = await health.symptoms_for([log.id for log in recent])
            user_context = build_user_context(
                today=today,
                starts=state.starts,
                expected_cycle_length=state.expected_cycle_length,
                period_length=state.period_length,
                prediction=state.prediction,
                recent_logs=[
                    {
                        "date": log.log_date.isoformat(),
                        "mood": log.mood,
                        "symptoms": [(s.name, s.severity) for s in symptoms.get(log.id, [])],
                    }
                    for log in recent
                ],
            )
        except Exception:
            logger.exception("personalisation_failed")

    orchestrator = ChatOrchestrator(provider, settings)

    async def event_stream():
        text_parts: list[str] = []
        sources: list | None = None
        yield _sse("meta", {"conversation_id": str(conversation_id), "title": title})
        async for event, payload in orchestrator.respond(body.content, history, chunks, user_context):
            if event == "sources":
                sources = payload
                yield _sse("sources", {"sources": payload})
            else:
                if event in ("delta", "safety"):
                    text_parts.append(payload)
                yield _sse(event, {"content": payload})
        answer = "".join(text_parts).strip()
        if answer:
            # The request-scoped session may already be closed while streaming, so use a new one.
            async with SessionLocal() as stream_session:
                await SqlAlchemyConversationRepository(stream_session).add_message(
                    conversation_id, "assistant", answer, sources
                )
                await stream_session.commit()
        yield _sse("done", {})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
