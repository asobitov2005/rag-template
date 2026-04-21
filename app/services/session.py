import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import orjson

from app.schemas.session import ChatSession, SessionMessage

SessionBackend = Literal["memory", "postgres"]


class SessionService:
    def __init__(
        self,
        ttl_minutes: int,
        max_messages: int,
        *,
        backend: SessionBackend = "memory",
        postgres_url: str = "",
        postgres_min_pool_size: int = 2,
        postgres_max_pool_size: int = 20,
        cleanup_interval_seconds: int = 60,
    ) -> None:
        self.ttl = timedelta(minutes=ttl_minutes)
        self.max_messages = max_messages
        self.backend = backend
        self._ttl_interval = f"{int(self.ttl.total_seconds())} seconds"

        # In-memory store (local/dev fallback)
        self._sessions: dict[str, ChatSession] = {}
        self._last_seen: dict[str, datetime] = {}
        self._lock = asyncio.Lock()

        # Postgres store (prod)
        self._postgres_url = postgres_url
        self._postgres_min_pool_size = postgres_min_pool_size
        self._postgres_max_pool_size = postgres_max_pool_size
        self._cleanup_interval_seconds = cleanup_interval_seconds
        self._pool: Any = None
        self._pool_lock = asyncio.Lock()
        self._cleanup_lock = asyncio.Lock()
        self._last_postgres_cleanup: datetime | None = None

    def _now(self) -> datetime:
        return datetime.now(UTC)

    async def initialize(self) -> None:
        if self.backend == "postgres":
            await self._get_pool()

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    def _trim(self, messages: list[SessionMessage]) -> list[SessionMessage]:
        if len(messages) <= self.max_messages:
            return messages
        return messages[-self.max_messages :]

    def _purge_expired_memory(self) -> None:
        now = self._now()
        expired = [
            session_id
            for session_id, seen_at in self._last_seen.items()
            if now - seen_at > self.ttl
        ]
        for session_id in expired:
            self._sessions.pop(session_id, None)
            self._last_seen.pop(session_id, None)

    def _touch_memory(self, session_id: str) -> None:
        now = self._now()
        self._last_seen[session_id] = now
        session = self._sessions[session_id]
        session.updated_at = now.isoformat()

    async def _get_pool(self) -> Any:
        if self._pool is not None:
            return self._pool

        async with self._pool_lock:
            if self._pool is None:
                import asyncpg

                self._pool = await asyncpg.create_pool(
                    dsn=self._postgres_url,
                    min_size=self._postgres_min_pool_size,
                    max_size=self._postgres_max_pool_size,
                    command_timeout=10,
                )
                await self._ensure_schema(self._pool)
        return self._pool

    async def _ensure_schema(self, pool: Any) -> None:
        async with pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TIMESTAMPTZ NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL,
                    messages JSONB NOT NULL DEFAULT '[]'::jsonb
                )
                """
            )
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_chat_sessions_expires_at
                ON chat_sessions (expires_at)
                """
            )

    async def _cleanup_expired_postgres(self) -> None:
        now = self._now()
        async with self._cleanup_lock:
            if self._last_postgres_cleanup is not None:
                elapsed = (now - self._last_postgres_cleanup).total_seconds()
                if elapsed < self._cleanup_interval_seconds:
                    return
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.execute("DELETE FROM chat_sessions WHERE expires_at <= NOW()")
            self._last_postgres_cleanup = now

    def _normalize_timestamp(self, value: datetime) -> str:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC).isoformat()
        return value.astimezone(UTC).isoformat()

    def _row_to_session(self, row: Any) -> ChatSession:
        raw_messages = row["messages"] or []
        messages = [SessionMessage.model_validate(item) for item in raw_messages]
        messages = self._trim(messages)
        return ChatSession(
            session_id=row["session_id"],
            created_at=self._normalize_timestamp(row["created_at"]),
            updated_at=self._normalize_timestamp(row["updated_at"]),
            messages=messages,
        )

    async def create_session(self, session_id: str | None = None) -> ChatSession:
        if self.backend == "memory":
            async with self._lock:
                self._purge_expired_memory()
                session = ChatSession(session_id=session_id or str(uuid4()))
                self._sessions[session.session_id] = session
                self._last_seen[session.session_id] = self._now()
                return session.model_copy(deep=True)

        await self._cleanup_expired_postgres()
        pool = await self._get_pool()
        sid = session_id or str(uuid4())
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO chat_sessions (session_id, created_at, updated_at, expires_at, messages)
                VALUES ($1, NOW(), NOW(), NOW() + $2::interval, '[]'::jsonb)
                ON CONFLICT (session_id) DO UPDATE SET
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    expires_at = EXCLUDED.expires_at,
                    messages = '[]'::jsonb
                RETURNING session_id, created_at, updated_at, messages
                """,
                sid,
                self._ttl_interval,
            )
        return self._row_to_session(row)

    async def ensure_session(self, session_id: str | None) -> ChatSession:
        if not session_id:
            return await self.create_session()

        if self.backend == "memory":
            async with self._lock:
                self._purge_expired_memory()
                existing = self._sessions.get(session_id)
                if existing is None:
                    session = ChatSession(session_id=session_id)
                    self._sessions[session_id] = session
                    self._last_seen[session_id] = self._now()
                    return session.model_copy(deep=True)
                self._touch_memory(session_id)
                return existing.model_copy(deep=True)

        await self._cleanup_expired_postgres()
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO chat_sessions (session_id, created_at, updated_at, expires_at, messages)
                VALUES ($1, NOW(), NOW(), NOW() + $2::interval, '[]'::jsonb)
                ON CONFLICT (session_id) DO UPDATE SET
                    updated_at = EXCLUDED.updated_at,
                    expires_at = EXCLUDED.expires_at,
                    created_at = CASE
                        WHEN chat_sessions.expires_at <= NOW()
                        THEN EXCLUDED.created_at
                        ELSE chat_sessions.created_at
                    END,
                    messages = CASE
                        WHEN chat_sessions.expires_at <= NOW()
                        THEN '[]'::jsonb
                        ELSE chat_sessions.messages
                    END
                RETURNING session_id, created_at, updated_at, messages
                """,
                session_id,
                self._ttl_interval,
            )
        return self._row_to_session(row)

    async def append_message(
        self,
        session_id: str,
        role: Literal["user", "assistant"],
        content: str,
    ) -> ChatSession:
        if self.backend == "memory":
            async with self._lock:
                self._purge_expired_memory()
                if session_id not in self._sessions:
                    self._sessions[session_id] = ChatSession(session_id=session_id)
                session = self._sessions[session_id]
                session.messages.append(SessionMessage(role=role, content=content))
                session.messages = self._trim(session.messages)
                self._touch_memory(session_id)
                return session.model_copy(deep=True)

        await self._cleanup_expired_postgres()
        pool = await self._get_pool()
        new_message = SessionMessage(role=role, content=content)

        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    SELECT session_id, created_at, updated_at, expires_at, messages
                    FROM chat_sessions
                    WHERE session_id = $1
                    FOR UPDATE
                    """,
                    session_id,
                )
                if row is None or row["expires_at"] <= self._now():
                    row = await conn.fetchrow(
                        """
                        INSERT INTO chat_sessions (
                            session_id,
                            created_at,
                            updated_at,
                            expires_at,
                            messages
                        )
                        VALUES ($1, NOW(), NOW(), NOW() + $2::interval, '[]'::jsonb)
                        ON CONFLICT (session_id) DO UPDATE SET
                            created_at = EXCLUDED.created_at,
                            updated_at = EXCLUDED.updated_at,
                            expires_at = EXCLUDED.expires_at,
                            messages = '[]'::jsonb
                        RETURNING session_id, created_at, updated_at, messages
                        """,
                        session_id,
                        self._ttl_interval,
                    )

                messages = [SessionMessage.model_validate(item) for item in (row["messages"] or [])]
                messages.append(new_message)
                messages = self._trim(messages)
                payload_json = orjson.dumps(
                    [message.model_dump() for message in messages]
                ).decode("utf-8")
                updated = await conn.fetchrow(
                    """
                    UPDATE chat_sessions
                    SET
                        messages = $2::jsonb,
                        updated_at = NOW(),
                        expires_at = NOW() + $3::interval
                    WHERE session_id = $1
                    RETURNING session_id, created_at, updated_at, messages
                    """,
                    session_id,
                    payload_json,
                    self._ttl_interval,
                )
        return self._row_to_session(updated)

    async def get_session(self, session_id: str) -> ChatSession | None:
        if self.backend == "memory":
            async with self._lock:
                self._purge_expired_memory()
                session = self._sessions.get(session_id)
                if session is None:
                    return None
                self._touch_memory(session_id)
                return session.model_copy(deep=True)

        await self._cleanup_expired_postgres()
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE chat_sessions
                SET updated_at = NOW(), expires_at = NOW() + $2::interval
                WHERE session_id = $1 AND expires_at > NOW()
                RETURNING session_id, created_at, updated_at, messages
                """,
                session_id,
                self._ttl_interval,
            )
        if row is None:
            return None
        return self._row_to_session(row)

    async def delete_session(self, session_id: str) -> bool:
        if self.backend == "memory":
            async with self._lock:
                self._purge_expired_memory()
                removed = self._sessions.pop(session_id, None)
                self._last_seen.pop(session_id, None)
                return removed is not None

        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "DELETE FROM chat_sessions WHERE session_id = $1 RETURNING session_id",
                session_id,
            )
        return row is not None

    async def build_history(self, session_id: str, limit_messages: int = 8) -> list[dict[str, str]]:
        session = await self.get_session(session_id)
        if session is None:
            return []
        recent = session.messages[-limit_messages:]
        return [{"role": message.role, "content": message.content} for message in recent]
