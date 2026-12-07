"""内存存储实现 —— 用于开发与测试。

⚠️ 刻意实现成**线程安全**（用 Lock）——
   测试里多个 async 任务并发跑时，不加锁会有偶发失败。

生产环境用 PostgreSQL 实现（见 README），接口完全一致。
"""

from __future__ import annotations

import asyncio
import hmac
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

from identity_core.entities import Credential, CredentialType, Identity, ProviderType, User

from identity_http.ports import SessionRecord

__all__ = [
    "InMemoryCredentialRepository",
    "InMemoryRepositories",
    "InMemorySessionRepository",
    "InMemoryUserRepository",
    "InMemoryVerificationCodeRepository",
]


@dataclass
class _VerificationEntry:
    """一条验证码记录。"""

    code: str
    expires_at: datetime


class InMemoryUserRepository:
    """内存用户表。"""

    def __init__(self) -> None:
        """初始化。"""
        self._users: dict[UUID, User] = {}
        self._lock = asyncio.Lock()

    async def get(self, user_id: UUID) -> User | None:
        """按 ID 查用户。"""
        async with self._lock:
            return self._users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        """按邮箱查用户。

        ⚠️ 邮箱要先小写归一 —— 与领域层 EmailAddress 规则一致，
           否则 `A@B.com` 和 `a@b.com` 会是两个用户。
        """
        normalized = email.strip().lower()
        async with self._lock:
            for user in self._users.values():
                if user.email is not None and user.email.value == normalized:
                    return user
        return None

    async def get_by_identity(
        self,
        provider: ProviderType,
        provider_user_id: str,
    ) -> User | None:
        """按第三方身份查用户。"""
        async with self._lock:
            for user in self._users.values():
                if user.find_identity(provider, provider_user_id) is not None:
                    return user
        return None

    async def save(self, user: User) -> User:
        """保存用户。"""
        async with self._lock:
            self._users[user.user_id] = user
            return user

    async def mark_email_verified(self, user_id: UUID) -> bool:
        """把用户的邮箱标记成已验证。

        ⚠️ ** 「邮箱已验证」是领域状态 **——
        ** ** 它在 `EmailAddress.verified` 上 **，
        ** ** 存储层只是把改过的 `User` 存回去 **。

        Args:
            user_id: 用户 id

        Returns:
            找到了并标记成功返回 `True`
        """
        user = await self.get(user_id)
        if user is None or user.email is None:
            return False

        await self.save(user.with_email(user.email.mark_verified()))
        return True

    async def exists_by_email(self, email: str) -> bool:
        """邮箱是否已被占用。"""
        return await self.get_by_email(email) is not None

    async def count(self) -> int:
        """用户总数。"""
        async with self._lock:
            return len(self._users)

    async def list_all(self) -> tuple[User, ...]:
        """列出**全部**用户。

        ⚠️ ** 「管账号」**要**跨用户**看 **。

        Returns:
            全部用户
        """
        async with self._lock:
            return tuple(self._users.values())


class InMemoryCredentialRepository:
    """内存凭证表。"""

    def __init__(self) -> None:
        """初始化。"""
        self._credentials: list[Credential] = []
        self._lock = asyncio.Lock()

    async def get_by_user_and_type(
        self,
        user_id: UUID,
        credential_type: CredentialType,
    ) -> Credential | None:
        """按用户 + 类型查凭证。"""
        async with self._lock:
            for credential in self._credentials:
                if credential.user_id == user_id and credential.credential_type == credential_type:
                    return credential
        return None

    async def get_oauth_credential(
        self,
        user_id: UUID,
        provider: ProviderType,
    ) -> Credential | None:
        """按用户 + 第三方平台查 OAuth 凭证。

        ⚠️ OAuth 凭证的 tokens 里存着 provider 标识，
           所以要比对 tokens["provider"]。
        """
        async with self._lock:
            for credential in self._credentials:
                if (
                    credential.user_id == user_id
                    and credential.credential_type == CredentialType.OAUTH_TOKEN
                    and credential.tokens.get("provider") == provider.value
                ):
                    return credential
        return None

    async def save(self, credential: Credential) -> Credential:
        """保存凭证（同类型同用户的覆盖旧的）。"""
        async with self._lock:
            for index, existing in enumerate(self._credentials):
                if (
                    existing.user_id == credential.user_id
                    and existing.credential_type == credential.credential_type
                    and existing.tokens.get("provider") == credential.tokens.get("provider")
                ):
                    self._credentials[index] = credential
                    return credential

            self._credentials.append(credential)
            return credential

    async def delete(self, user_id: UUID, credential_type: CredentialType) -> None:
        """删除凭证。"""
        async with self._lock:
            self._credentials = [
                credential
                for credential in self._credentials
                if not (
                    credential.user_id == user_id and credential.credential_type == credential_type
                )
            ]


class InMemoryVerificationCodeRepository:
    """内存验证码表。"""

    def __init__(self) -> None:
        """初始化。"""
        self._codes: dict[tuple[str, str], _VerificationEntry] = {}
        self._lock = asyncio.Lock()

    async def store(
        self,
        target: str,
        code: str,
        purpose: str,
        ttl_seconds: int = 300,
    ) -> None:
        """存验证码。

        ⚠️ key 含 purpose —— 「注册用码」和「改密码用码」互不干扰。
        """
        expires_at = datetime.now(UTC) + timedelta(seconds=ttl_seconds)
        async with self._lock:
            self._codes[(target, purpose)] = _VerificationEntry(code=code, expires_at=expires_at)

    async def verify_and_consume(self, target: str, code: str, purpose: str) -> bool:
        """校验并消费验证码。

        ⚠️ **一次性** —— 校验通过后立即删除，
           同一个码不能被重复使用。
        """
        key = (target, purpose)
        async with self._lock:
            entry = self._codes.get(key)
            if entry is None:
                return False

            # 过期就清掉
            if datetime.now(UTC) > entry.expires_at:
                del self._codes[key]
                return False

            if entry.code != code:
                return False

            # ✅ 消费掉 —— 一次性
            del self._codes[key]
            return True

    async def invalidate(self, target: str, purpose: str) -> None:
        """作废某用途下的所有验证码。"""
        async with self._lock:
            self._codes.pop((target, purpose), None)


@dataclass
class InMemorySessionRepository:
    """内存会话表。

    ⚠️ **落库的是哈希** —— 明文 token 只在登录成功的那一刻发给浏览器。

    ⚠️ **线程安全** —— 与本文件其他仓储一致（测试里多个 async 任务并发跑）。
    """

    def __init__(self) -> None:
        """初始化。"""
        self._sessions: dict[str, SessionRecord] = {}
        self._lock = asyncio.Lock()

    async def create(self, record: SessionRecord) -> None:
        """存一个会话。

        Args:
            record: 会话记录
        """
        async with self._lock:
            self._sessions[record.session_id] = record

    async def get_by_token_hash(self, token_hash: str) -> SessionRecord | None:
        """按 token 哈希查会话。

        ⚠️ **用常数时间比较** —— `==` 会在第一个不同的字节就返回，
           攻击者能靠响应时间「猜」出哈希。

        Args:
            token_hash: token 的哈希

        Returns:
            会话；不存在返回 None
        """
        async with self._lock:
            for record in self._sessions.values():
                if hmac.compare_digest(record.token_hash, token_hash):
                    return record
        return None

    async def delete(self, session_id: str) -> None:
        """删一个会话。

        Args:
            session_id: 会话 id
        """
        async with self._lock:
            self._sessions.pop(session_id, None)

    async def delete_all_for_user(self, user_id: str) -> int:
        """删掉某个用户的全部会话。

        ⚠️ **「退出所有设备」用** —— 事件传播到各站时调这个。

        Args:
            user_id: 用户 id

        Returns:
            删掉几个
        """
        async with self._lock:
            doomed = [
                record.session_id
                for record in self._sessions.values()
                if record.user_id == user_id
            ]
            for session_id in doomed:
                self._sessions.pop(session_id, None)
        return len(doomed)


@dataclass
class InMemoryRepositories:
    """四个仓储的容器 —— 方便整体注入。

    ⚠️ ** 必须有 `@dataclass` 装饰器 **——
    ** ** 否则 `field(default_factory=...)` 只是普通类属性 **，
    ** ** 访问 `repositories.users` 拿到的是 `Field` 对象而不是仓储实例 **。

    ** ⚠️ 实测踩过 **：
    ** 报 `'Field' object has no attribute 'get_by_email'` **。
    """

    users: InMemoryUserRepository = field(default_factory=InMemoryUserRepository)
    credentials: InMemoryCredentialRepository = field(default_factory=InMemoryCredentialRepository)
    verification_codes: InMemoryVerificationCodeRepository = field(
        default_factory=InMemoryVerificationCodeRepository
    )
    sessions: InMemorySessionRepository = field(default_factory=InMemorySessionRepository)


def build_identity(user: User, provider: ProviderType, provider_user_id: str) -> Identity:
    """给用户造一个身份（测试辅助）。"""
    return Identity(
        provider=provider,
        provider_user_id=provider_user_id,
        user_id=user.user_id,
    )
