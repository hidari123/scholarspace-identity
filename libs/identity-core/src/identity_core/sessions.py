"""会话与授权凭证 —— ** 登录流程要用的那几样 **。

⚠️ 为什么单独一个模块：
   `entities.py` 是**用户的身份**，
   这里管的是**「登录之后拿到的东西」**——
   会话、第三方授权的临时状态、跨站换票的授权码。

⚠️ **不放 JWT** —— 会话是**不透明 token**（opaque token）：
   · 想撤销立刻能撤销（改库就行，不用等过期）；
   · 审计能查到「这个会话是谁开的、什么时候开的」；
   · 库被拖走也没用（** 落库的是哈希，不是明文 **）。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

__all__ = [
    "AUTHORIZATION_CODE_TTL",
    "SESSION_TTL_SECONDS",
    "AuthorizationCode",
    "LogoutEvent",
    "OAuthState",
    "Session",
    "ThirdPartyBinding",
    "generate_token",
]


#: 会话有效期（秒）—— 30 天。
SESSION_TTL_SECONDS = 30 * 24 * 3600

#: 跨站授权码的有效期（秒）—— 10 分钟。
#:
#: ⚠️ 用户从点「登录」到完成换票，正常不会超过一分钟。
AUTHORIZATION_CODE_TTL = 10 * 60


def generate_token(nbytes: int = 32) -> str:
    """生成随机 token。

    Args:
        nbytes: 随机字节数

    Returns:
        URL 安全的 token
    """
    return uuid.uuid4().hex + uuid.uuid4().hex[: nbytes // 4]


@dataclass(frozen=True, slots=True)
class Session:
    """登录会话。

    ⚠️ **`token_hash` 是哈希，不是明文** ——
       明文只在签发那一刻返回给客户端一次。
    """

    #: 会话 id。
    session_id: str
    #: 用户 id。
    user_id: uuid.UUID
    #: ** 落库的 token 哈希 **。
    token_hash: str
    #: 创建时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    #: 过期时间。
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC) + timedelta(seconds=SESSION_TTL_SECONDS))
    #: 最后使用时间。
    last_used_at: datetime | None = None
    #: 客户端 IP。
    ip: str = ""
    #: 客户端 UA。
    user_agent: str = ""

    def is_expired(self, now: datetime | None = None) -> bool:
        """会话过期了吗。

        Args:
            now: 当前时间（** 默认取现在 **）

        Returns:
            过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at

    def is_valid(self, now: datetime | None = None) -> bool:
        """会话还有效吗。

        Args:
            now: 当前时间

        Returns:
            有效返回 `True`
        """
        return not self.is_expired(now)


@dataclass(frozen=True, slots=True)
class OAuthState:
    """第三方授权的临时状态 —— ** 防 CSRF **。

    ⚠️ 授权码回来时必须**原样带回**这个 state，
       否则攻击者能把自己的授权码塞进来。
    """

    #: state 值。
    state: str
    #: 发起授权的用户（** 没登录的话是空的 **）。
    user_id: uuid.UUID | None = None
    #: 要授权的 provider。
    provider: str = ""
    #: 创建时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    #: 过期时间。
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC) + timedelta(minutes=10))
    #: 回跳地址 —— ** ⚠️ 只允许站内路径 **。
    redirect_to: str = "/"

    def is_expired(self, now: datetime | None = None) -> bool:
        """过期了吗。

        Args:
            now: 当前时间

        Returns:
            过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at


@dataclass(frozen=True, slots=True)
class ThirdPartyBinding:
    """第三方账号绑定。

    ⚠️ `provider_user_id`（如微信 openid）**不是昵称** ——
       昵称会变，openid 不会。
    """

    #: 用户 id。
    user_id: uuid.UUID
    #: provider 名（** `wechat` / `google` … **）。
    provider: str
    #: provider 那边的用户 id。
    provider_user_id: str
    #: 绑定的 access token（** 可能是空的 **）。
    access_token: str = ""
    #: 绑定的 refresh token。
    refresh_token: str = ""
    #: 额外的原始数据。
    raw: dict[str, Any] = field(default_factory=dict)
    #: 绑定时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class AuthorizationCode:
    """跨站授权码 —— ** 一次性过站票 **。

    ⚠️ ** identity 站只看到这串不透明的码 **，
       ** 它看不到「回哪儿」** —— 回跳地址存在**发起方那个站自己那边**。
       ** 这比直接把 `redirect_uri` 传给 identity 更安全 **。
    """

    #: 授权码（** 落库的是哈希 **）。
    code_hash: str
    #: 哪个站来换的。
    client_id: str
    #: 用户 id。
    user_id: uuid.UUID
    #: 创建时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    #: 过期时间。
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC) + timedelta(seconds=AUTHORIZATION_CODE_TTL))
    #: 一次性 —— ** 换过就作废 **。
    used_at: datetime | None = None
    #: 绑定的会话 id —— ** 换票时用它 **。
    session_id: str = ""

    def is_expired(self, now: datetime | None = None) -> bool:
        """过期了吗。

        Args:
            now: 当前时间

        Returns:
            过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at

    def is_used(self) -> bool:
        """用过了吗。

        Returns:
            用过返回 `True`
        """
        return self.used_at is not None


@dataclass(frozen=True, slots=True)
class LogoutEvent:
    """退出事件 —— ** 广播给所有站 **。

    ⚠️ ** 「你在 A 站退出了，B 站也要退」** ——
       ** 靠这个事件传播 **。
    """

    #: 用户 id。
    user_id: uuid.UUID
    #: 事件类型。
    event_type: str = "identity.user_logged_out"
    #: 哪些站收到了。
    sites: tuple[str, ...] = ()
    #: 发生时间。
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
