"""存储端口 —— 领域层与应用层之间的契约。

⚠️ 端口定义在**应用层**（application），实现放在**基础设施层**（infrastructure）。

这样做的目的：
  · 领域/应用层不依赖 SQLAlchemy —— 换数据库不用改业务逻辑
  · 测试可以塞内存实现，不用起数据库
  · 符合 ADR 的四层架构（domain → application → infrastructure → interfaces）
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from uuid import UUID

from identity_core.entities import Credential, CredentialType, ProviderType, User

__all__ = [
    "CredentialRepository",
    "SessionRecord",
    "SessionRepository",
    "UserRepository",
    "VerificationCodeRepository",
]


@runtime_checkable
class UserRepository(Protocol):
    """用户表存储端口。"""

    async def get(self, user_id: UUID) -> User | None:
        """按 ID 查用户。

        Args:
            user_id: 用户 ID

        Returns:
            用户，不存在返回 None
        """
        ...

    async def get_by_email(self, email: str) -> User | None:
        """按邮箱查用户。

        ⚠️ 邮箱要先小写归一 —— 与领域层的 EmailAddress 规则一致。
        """
        ...

    async def get_by_identity(
        self,
        provider: ProviderType,
        provider_user_id: str,
    ) -> User | None:
        """按第三方身份查用户。

        ⚠️ 这是「用微信登录」的关键查询 ——
           用 provider_user_id（openid），不是昵称。
        """
        ...

    async def save(self, user: User) -> User:
        """保存用户（新增或更新）。"""
        ...

    async def mark_email_verified(self, user_id: UUID) -> bool:
        """把用户的邮箱标记成已验证。

        ⚠️ ** 「邮箱已验证」是领域状态 **——
        ** ** 它在 `EmailAddress.verified` 上 **。

        Args:
            user_id: 用户 id

        Returns:
            找到了并标记成功返回 `True`
        """
        ...

    async def exists_by_email(self, email: str) -> bool:
        """邮箱是否已被占用。"""
        ...

    async def count(self) -> int:
        """用户总数 —— 管理后台用。"""
        ...

    async def list_all(self) -> tuple[User, ...]:
        """列出**全部**用户。

        ⚠️ ** 为什么单独加这个 **——
        ** ** ** ** ** 「管账号」**是管理面板的功能 **，
        ** ** * ** ** 它要**跨用户**看 **。

        Returns:
            全部用户
        """
        ...


@runtime_checkable
class CredentialRepository(Protocol):
    """凭证表存储端口。"""

    async def get_by_user_and_type(
        self,
        user_id: UUID,
        credential_type: CredentialType,
    ) -> Credential | None:
        """按用户 + 类型查凭证。

        ⚠️ 一个用户可以有多条 OAuth 凭证（微信 + Google），
           所以还要能按 provider 细分 —— 见 get_oauth_credential。
        """
        ...

    async def get_oauth_credential(
        self,
        user_id: UUID,
        provider: ProviderType,
    ) -> Credential | None:
        """按用户 + 第三方平台查 OAuth 凭证。"""
        ...

    async def save(self, credential: Credential) -> Credential:
        """保存凭证。"""
        ...

    async def delete(self, user_id: UUID, credential_type: CredentialType) -> None:
        """删除凭证。"""
        ...


@runtime_checkable
class VerificationCodeRepository(Protocol):
    """验证码存储端口（邮箱/短信验证码）。

    ⚠️ 需要支持「按用途查询」——
       「注册用验证码」和「改密码用验证码」即使码相同也不能混用。
    """

    async def store(
        self,
        target: str,
        code: str,
        purpose: str,
        ttl_seconds: int = 300,
    ) -> None:
        """存验证码。

        Args:
            target: 邮箱或手机号
            code: 验证码
            purpose: 用途（register / reset_password / bind_email）
            ttl_seconds: 有效期
        """
        ...

    async def verify_and_consume(self, target: str, code: str, purpose: str) -> bool:
        """校验并消费验证码。

        ⚠️ **一次性** —— 校验通过后立即作废，
           否则同一个码能被反复使用。
        """
        ...

    async def invalidate(self, target: str, purpose: str) -> None:
        """作废某用途下的所有验证码。"""
        ...


@dataclass(frozen=True, slots=True)
class SessionRecord:
    """一条会话记录。

    ⚠️ **只有 token 的哈希要落库** ——
       明文 token 只在登录成功的那一刻发给浏览器。
       数据库泄露了也拿不到可直接用的凭证。
    """

    #: 会话 id。
    session_id: str
    #: 用户 id。
    user_id: str
    #: token 的哈希（** 不是明文 **）。
    token_hash: str
    #: 过期时间（** Unix 秒 **）。
    expires_at: float
    #: 创建时间（** Unix 秒 **）。
    created_at: float
    #: 什么设备登的（** 审计用 **）。
    user_agent: str = ""

    def is_expired(self, now: float | None = None) -> bool:
        """判断会话是否过期。

        Args:
            now: 当前时间（** Unix 秒 **）

        Returns:
            已过期返回 True
        """
        return (now if now is not None else time.time()) >= self.expires_at


@runtime_checkable
class SessionRepository(Protocol):
    """会话表存储端口。

    ⚠️ **这是「站本地会话」的存储** ——
       跨站换票成功后，**每个站各自建一条**。

    ⚠️ 跟「identity 自己的会话」是**两回事**——
       ** 那张表管的是「identity 站点自己的登录态」**，
       ** 这张表管的是「跨站换来的登录态」**。
    """

    async def create(self, record: SessionRecord) -> None:
        """存一个会话。

        Args:
            record: 会话记录
        """
        ...

    async def get_by_token_hash(self, token_hash: str) -> SessionRecord | None:
        """按 token 哈希查会话。

        Args:
            token_hash: token 的哈希

        Returns:
            会话；不存在返回 None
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
