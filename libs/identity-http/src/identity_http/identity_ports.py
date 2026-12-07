"""身份侧端口 —— **「你是谁」那半边的存储契约**。

⚠️ 跟 `ports.py` 的区别：
   · `ports.py` —— **站侧**（** 跨站换来的登录态 **）；
   · ** 这里** —— ** identity 侧**（** identity 自己的登录态 **）。

⚠️ 为什么分开：
   站侧的会话是「**别的站发过来的**」，
   identity 侧的会话是「**用户在 identity 登录的**」——
   ** 生命周期不同、清理时机不同、查询维度不同 **。
   ** 混在一张表里会互相干扰 **。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from identity_core.security import SecurityEvent
from identity_core.sessions import OAuthState, Session
from identity_core.verification import VerificationToken

from identity_http.ports import (
    UserRepository as _UserRepository,
)

__all__ = [
    "EmailSender",
    "IdentitySessionRepository",
    "OAuthStateRepository",
    "SecurityEventRepository",
    "SessionRepository",
    "UserRepository",
    "VerificationTokenRepository",
]

#: 用户仓储 —— ** 从站侧的 `ports` 转出 **。
#:
#: ⚠️ ** 跨站用例要的是「用户仓储」**，
#: ** ** 而站侧的 `ports.py` 里正好有 **。
UserRepository = _UserRepository


@runtime_checkable
class IdentitySessionRepository(Protocol):
    """identity 自己的会话仓储。

    ⚠️ **落库的是 token 哈希** ——
       明文只在登录成功的那一刻发给浏览器一次。
    """

    async def create(self, session: Session) -> None:
        """存一个会话。

        Args:
            session: 会话
        """
        ...

    async def get_by_token_hash(self, token_hash: str) -> Session | None:
        """按 token 哈希查会话。

        Args:
            token_hash: token 的哈希

        Returns:
            会话；不存在返回 `None`
        """
        ...

    async def delete(self, session_id: str) -> None:
        """删一个会话。

        Args:
            session_id: 会话 id
        """
        ...

    async def delete_all_for_user(self, user_id: str) -> int:
        """删掉某个用户的全部会话。

        ⚠️ **「退出所有设备」用** —— 事件传播到各站时调这个。

        Args:
            user_id: 用户 id

        Returns:
            删掉几个
        """
        ...

    async def list_for_user(self, user_id: str) -> tuple[Session, ...]:
        """列出某个用户的会话 —— ** 管理后台用 **。

        Args:
            user_id: 用户 id

        Returns:
            会话列表
        """
        ...


@runtime_checkable
class OAuthStateRepository(Protocol):
    """第三方授权 state 仓储 —— ** 防 CSRF **。"""

    async def put(self, state: OAuthState) -> None:
        """存一个 state。

        Args:
            state: state
        """
        ...

    async def take(self, state_value: str) -> OAuthState | None:
        """取出并作废一个 state —— ** 一次性 **。

        Args:
            state_value: state 值

        Returns:
            state；不存在或过期返回 `None`
        """
        ...


@runtime_checkable
class VerificationTokenRepository(Protocol):
    """验证 token 仓储 —— ** 邮箱验证 / 找回密码 **。

    ⚠️ **取出即删** —— 一次性。
    """

    async def put(self, token: VerificationToken) -> None:
        """存一个 token。

        Args:
            token: token
        """
        ...

    async def take(self, token_hash: str, purpose: str) -> VerificationToken | None:
        """取出并作废一个 token。

        ⚠️ **用途不对不算取出** —— 否则「邮箱验证的 token 能拿去改密码」。

        Args:
            token_hash: token 的哈希
            purpose: 用途

        Returns:
            token；不存在 / 用途不对返回 `None`
        """
        ...

    async def delete_all_for_user(self, user_id: str, purpose: str) -> None:
        """删掉某用户某用途下的全部 token。

        ⚠️ ** 发新信之前要删旧的 **——否则旧链接还能用 **。

        Args:
            user_id: 用户 id
            purpose: 用途
        """
        ...


@runtime_checkable
class SecurityEventRepository(Protocol):
    """安全事件仓储 —— ** 记录 + 订阅 **。

    ⚠️ authentik：「让突增能被发现，**而不只是被记录**」。
    """

    async def record(self, event: SecurityEvent) -> None:
        """记一条事件。

        Args:
            event: 安全事件
        """
        ...

    async def list_all(self) -> tuple[SecurityEvent, ...]:
        """列出所有事件。

        ⚠️ ** 为什么需要它 **——
        ** ** ** 审计**要能查「发生过什么」**。

        Returns:
            事件列表
        """
        ...

    def subscribe(self, handler: Callable[[SecurityEvent], None]) -> None:
        """挂一个订阅者 —— 突增时触发告警。

        Args:
            handler: 收到事件时调用的函数
        """
        ...


@runtime_checkable
class EmailSender(Protocol):
    """邮件发送器。"""

    async def send(
        self,
        to: str,
        subject: str,
        body: str,
    ) -> bool:
        """发一封邮件。

        Args:
            to: 收件人
            subject: 标题
            body: 正文

        Returns:
            成功返回 `True`
        """
        ...


#: 会话仓储 —— ** identity 自己的会话 **。
#:
#: ⚠️ ** 跟站侧的 `SessionRecord` 不是一回事 **——
#: ** 跨站换票用的是这个 **（** 返回 `Session` **）。
SessionRepository = IdentitySessionRepository
