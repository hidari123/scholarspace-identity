"""组装根 —— ** 把所有实现拼起来 **。

⚠️ ** 为什么要有组装根 **——
** ** 换数据库 / 换邮件服务时**只改这一个文件 **，
** ** 用例和路由一行都不用动 **。

⚠️ ** 用 `functools.cache` 做单例 **——
** ** 会话仓储、验证 token 仓储、安全事件仓储都有状态 **，
** ** 每次请求新建一个的话，** 刚发的 token 就查不到了 **。
"""

from __future__ import annotations

from functools import cache

from identity_http.cross_site_ports import CrossSiteContext
from identity_http.email import build_email_sender
from identity_http.identity_ports import (
    EmailSender,
    IdentitySessionRepository,
    OAuthStateRepository,
    SecurityEventRepository,
    VerificationTokenRepository,
)
from identity_http.storage.cross_site_memory import (
    InMemoryAuthorizationCodeRepository,
    StaticClientRegistry,
)
from identity_http.storage.identity_memory import (
    InMemoryIdentitySessionRepository,
    InMemoryOAuthStateRepository,
    InMemorySecurityEventRepository,
    InMemoryVerificationTokenRepository,
)
from identity_http.storage.in_memory import InMemoryRepositories
from identity_http.use_cases import IdentityContext

__all__ = [
    "build_cross_site_context",
    "build_email_sender",
    "build_identity_context",
    "build_identity_sessions",
    "build_oauth_states",
    "build_repositories",
    "build_security_events",
    "build_verification_tokens",
]


@cache
def build_identity_sessions() -> IdentitySessionRepository:
    """组装 identity 自己的会话仓储。

    ⚠️ ** 默认是内存实现** —— 生产环境在这里换成 PostgreSQL 仓储。

    Returns:
        会话仓储
    """
    return InMemoryIdentitySessionRepository()


@cache
def build_oauth_states() -> OAuthStateRepository:
    """组装 OAuth state 仓储。

    Returns:
        state 仓储
    """
    return InMemoryOAuthStateRepository()


@cache
def build_verification_tokens() -> VerificationTokenRepository:
    """组装验证 token 仓储。

    ⚠️ ** token 有状态（** 取出即删 **）**，
    ** ** 每次请求新建一个的话，** 刚发的 token 就查不到了 **。

    Returns:
        验证 token 仓储
    """
    return InMemoryVerificationTokenRepository()


@cache
def build_security_events() -> SecurityEventRepository:
    """组装安全事件仓储。

    ⚠️ ** 生产环境要落库** —— 内存版重启就没了。

    Returns:
        安全事件仓储
    """
    return InMemorySecurityEventRepository()


@cache
def build_email_sender_cached() -> EmailSender:
    """组装邮件发送器。

    ⚠️ ** 用 `functools.cache` 做单例 **——** SMTP 连接复用 **。

    Returns:
        邮件发送器
    """
    return build_email_sender()


@cache
def build_repositories() -> InMemoryRepositories:
    """组装仓储容器。

    ⚠️ ** 用户仓储和凭证仓储跟站侧共用一套**——
    ** ** 因为「用户是谁」是同一个用户 **。
    ** ** 拆成两套的话，** 站侧查不到 identity 侧建的用户 **。

    Returns:
        仓储容器
    """
    return InMemoryRepositories()


@cache
def build_identity_context() -> IdentityContext:
    """组装身份上下文。

    Returns:
        身份上下文
    """
    repositories = build_repositories()

    return IdentityContext(
        users=repositories.users,
        credentials=repositories.credentials,
        sessions=build_identity_sessions(),
        tokens=build_verification_tokens(),
        email=build_email_sender_cached(),
        events=build_security_events(),
    )


@cache
def build_cross_site_context() -> CrossSiteContext:
    """组装跨站授权上下文。

    ⚠️ ** 授权码有状态（** 取出即删 **）**，
    ** ** 每次请求新建一个的话，** 刚发的码就查不到了 **。

    Returns:
        跨站上下文
    """
    return CrossSiteContext(
        authorization_codes=InMemoryAuthorizationCodeRepository(),
        clients=StaticClientRegistry(),
    )
