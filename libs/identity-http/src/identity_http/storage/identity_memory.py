"""身份侧的内存存储 —— ** 开发 / 测试用 **。

⚠️ ** 生产环境要换 PostgreSQL **——
** 换的时候只改组装根，** 用例和路由一行都不用动 **。
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
from collections.abc import Callable

from identity_core.security import SecurityEvent
from identity_core.sessions import OAuthState, Session
from identity_core.verification import VerificationToken

__all__ = [
    "InMemoryIdentitySessionRepository",
    "InMemoryOAuthStateRepository",
    "InMemorySecurityEventRepository",
    "InMemoryVerificationTokenRepository",
]


class InMemoryIdentitySessionRepository:
    """identity 自己的会话仓储（内存版）。"""

    __slots__ = ("_sessions",)

    def __init__(self) -> None:
        """建一个空仓储。"""
        self._sessions: dict[str, Session] = {}

    async def create(self, session: Session) -> None:
        """存一个会话。

        Args:
            session: 会话
        """
        self._sessions[session.session_id] = session

    async def get_by_token_hash(self, token_hash: str) -> Session | None:
        """按 token 哈希查会话。

        Args:
            token_hash: token 的哈希

        Returns:
            会话；不存在返回 `None`
        """
        for session in self._sessions.values():
            if hmac.compare_digest(session.token_hash, token_hash):
                return session
        return None

    async def delete(self, session_id: str) -> None:
        """删一个会话。

        Args:
            session_id: 会话 id
        """
        self._sessions.pop(session_id, None)

    async def delete_all_for_user(self, user_id: str) -> int:
        """删掉某用户的全部会话。

        Args:
            user_id: 用户 id

        Returns:
            删掉几个
        """
        doomed = [
            session.session_id
            for session in self._sessions.values()
            if str(session.user_id) == user_id
        ]
        for session_id in doomed:
            del self._sessions[session_id]
        return len(doomed)

    async def list_for_user(self, user_id: str) -> tuple[Session, ...]:
        """列出某用户的会话。

        Args:
            user_id: 用户 id

        Returns:
            会话列表
        """
        return tuple(
            session
            for session in self._sessions.values()
            if str(session.user_id) == user_id
        )


class InMemoryOAuthStateRepository:
    """OAuth state 仓储（内存版）。"""

    __slots__ = ("_states",)

    def __init__(self) -> None:
        """建一个空仓储。"""
        self._states: dict[str, OAuthState] = {}

    async def put(self, state: OAuthState) -> None:
        """存一个 state。

        Args:
            state: state
        """
        self._states[state.state] = state

    async def take(self, state_value: str) -> OAuthState | None:
        """取出并作废一个 state。

        ⚠️ ** 过期的不给 **。

        Args:
            state_value: state 值

        Returns:
            state；不存在或过期返回 `None`
        """
        state = self._states.pop(state_value, None)
        if state is None or state.is_expired():
            return None
        return state


class InMemoryVerificationTokenRepository:
    """验证 token 仓储（内存版）。"""

    __slots__ = ("_lock", "_tokens")

    def __init__(self) -> None:
        """建一个空仓储。"""
        self._tokens: dict[str, VerificationToken] = {}
        self._lock = asyncio.Lock()

    async def put(self, token: VerificationToken) -> None:
        """存一个 token。

        Args:
            token: token
        """
        async with self._lock:
            self._tokens[token.token_hash] = token

    async def take(self, token_hash: str, purpose: str) -> VerificationToken | None:
        """取出并作废一个 token。

        ⚠️ **用途不对不算取出** —— 否则「邮箱验证的 token 能拿去改密码」。

        Args:
            token_hash: token 的哈希
            purpose: 用途

        Returns:
            token；不存在 / 用途不对返回 `None`
        """
        async with self._lock:
            token = self._tokens.get(token_hash)
            if token is None or token.purpose != purpose:
                return None
            del self._tokens[token_hash]
            return token

    async def delete_all_for_user(self, user_id: str, purpose: str) -> None:
        """删掉某用户某用途下的全部 token。

        Args:
            user_id: 用户 id
            purpose: 用途
        """
        async with self._lock:
            doomed = [
                key
                for key, token in self._tokens.items()
                if token.user_id == user_id and token.purpose == purpose
            ]
            for key in doomed:
                del self._tokens[key]


class InMemorySecurityEventRepository:
    """安全事件仓储（内存版）。

    ⚠️ ** 生产环境要落库** —— 内存版重启就没了，** 而且查不动历史 **。
    """

    __slots__ = ("_events", "_lock", "_subscribers")

    #: 最多留几条 —— 内存版不能无限增长。
    MAX_EVENTS = 10_000

    def __init__(self) -> None:
        """建一个空仓储。"""
        self._events: list[SecurityEvent] = []
        self._subscribers: list[Callable[[SecurityEvent], None]] = []
        self._lock = asyncio.Lock()

    async def list_all(self) -> tuple[SecurityEvent, ...]:
        """列出所有事件。

        ⚠️ ** 为什么需要它 **——
        ** ** ** 审计**要能查「发生过什么」**，
        ** ** ** 冒充**要能查「谁进去过、理由是什么」**。

        Returns:
            事件列表（** 按发生顺序 **）
        """
        async with self._lock:
            return tuple(self._events)

    async def record(self, event: SecurityEvent) -> None:
        """记一条事件，** 并通知所有订阅者 **。

        ⚠️ **订阅者抛异常不能影响记录**——
        ** 否则一个坏掉的告警会让登录失败都记不上 **。

        Args:
            event: 安全事件
        """
        async with self._lock:
            self._events.append(event)
            if len(self._events) > self.MAX_EVENTS:
                del self._events[: len(self._events) - self.MAX_EVENTS]

            subscribers = list(self._subscribers)

        for subscriber in subscribers:
            #  ⚠️ 订阅者坏了不能影响主流程。
            with contextlib.suppress(Exception):
                subscriber(event)

    def subscribe(self, handler: Callable[[SecurityEvent], None]) -> None:
        """挂一个订阅者 —— ** 突增时触发告警 **。

        Args:
            handler: 收到事件时调用的函数
        """
        self._subscribers.append(handler)

    def unsubscribe(self, handler: Callable[[SecurityEvent], None]) -> None:
        """摘掉一个订阅者。

        Args:
            handler: 要摘的函数
        """
        if handler in self._subscribers:
            self._subscribers.remove(handler)

    def all(self) -> tuple[SecurityEvent, ...]:
        """所有事件（测试 / 排查用）。

        Returns:
            事件列表
        """
        return tuple(self._events)

    def count(self, event_type: str = "") -> int:
        """数事件。

        Args:
            event_type: 只数这种类型（** 空 = 全数 **）

        Returns:
            数量
        """
        if not event_type:
            return len(self._events)
        return sum(1 for event in self._events if event.event_type.value == event_type)

    async def clear(self) -> None:
        """清空 —— ** 测试用 **。"""
        async with self._lock:
            self._events.clear()


def hash_session_token(token: str) -> str:
    """算会话 token 的哈希。

    Args:
        token: 明文 token

    Returns:
        SHA-256 哈希
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
