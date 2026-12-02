from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Conversation, Message


class SqlAlchemyConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_owned(self, conversation_id: UUID, user_id: UUID) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: UUID, limit: int = 100) -> list[Conversation]:
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars())

    async def create(self, user_id: UUID, title: str = "New conversation") -> Conversation:
        item = Conversation(user_id=user_id, title=title)
        self.session.add(item)
        await self.session.flush()
        return item

    async def messages(self, conversation_id: UUID, limit: int | None = 12) -> list[Message]:
        """Most recent ``limit`` messages in chronological order (all messages if limit is None)."""
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
        )
        if limit is not None:
            query = query.limit(limit)
        result = await self.session.execute(query)
        return list(reversed(result.scalars().all()))

    async def add_message(
        self, conversation_id: UUID, role: str, content: str, sources: list | None = None
    ) -> Message:
        message = Message(
            conversation_id=conversation_id, role=role, content=content, sources=sources
        )
        self.session.add(message)
        conversation = await self.session.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = datetime.now(UTC)
        await self.session.flush()
        return message

    async def delete(self, conversation: Conversation) -> None:
        await self.session.execute(delete(Message).where(Message.conversation_id == conversation.id))
        await self.session.delete(conversation)
