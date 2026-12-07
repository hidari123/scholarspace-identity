"""组装根 —— ** 把所有实现拼起来 **。

⚠️ ** 为什么要有组装根 **——
** ** 换数据库 / 换邮件服务时**只改这一个文件 **，
** ** 用例和路由一行都不用动 **。

⚠️ ** 用 `functools.cache` 做单例 **——
** ** 会话仓储、验证 token 仓储、安全事件仓储都有状态 **，
** ** 每次请求新建一个的话，** 刚发的 token 就查不到了 **。
"""

from __future__ import annotations

import os
from functools import cache

from identity_providers import TotpService, WebAuthnService

from identity_http.consent import ConsentRepository
from identity_http.cross_site_ports import CrossSiteContext
from identity_http.email import build_email_sender
from identity_http.identity_ports import (
    EmailSender,
    IdentitySessionRepository,
    OAuthStateRepository,
    SecurityEventRepository,
    VerificationTokenRepository,
)
from identity_http.mfa import MfaContext
from identity_http.mfa_ports import MfaRepository, WebAuthnChallengeRepository
from identity_http.registration import InvitationRepository
from identity_http.storage.consent_memory import InMemoryConsentRepository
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
from identity_http.storage.invitation_memory import InMemoryInvitationRepository
from identity_http.storage.mfa_memory import (
    InMemoryMfaRepository,
    InMemoryWebAuthnChallengeRepository,
)
from identity_http.use_cases import IdentityContext

__all__ = [
    "build_consent_repository",
    "build_cross_site_context",
    "build_email_sender",
    "build_identity_context",
    "build_identity_sessions",
    "build_mfa_context",
    "build_mfa_repository",
    "build_oauth_states",
    "build_repositories",
    "build_security_events",
    "build_totp_service",
    "build_verification_tokens",
    "build_webauthn_challenges",
    "build_webauthn_service",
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
        consents=build_consent_repository(),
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
            consent=build_consent_repository(),
    )


@cache
def build_mfa_repository() -> MfaRepository:
    """组装 MFA 配置仓储。

    ⚠️ ** 默认是内存实现 **——
    ** ** 生产环境在这里换成真库 **，
    ** ** ** 并且**必须加密存 TOTP 密钥** **。

    Returns:
        MFA 仓储
    """
    return InMemoryMfaRepository()


@cache
def build_webauthn_challenges() -> WebAuthnChallengeRepository:
    """组装 WebAuthn challenge 仓储。

    ⚠️ ** ** challenge 是一次性的 **——
    ** ** 生产环境要用带 TTL 的 Redis **。

    Returns:
        challenge 仓储
    """
    return InMemoryWebAuthnChallengeRepository()


@cache
def build_webauthn_service() -> WebAuthnService:
    """组装 WebAuthn 服务。

    ⚠️ **`rp_id` 是「站点域名」**——
    ** ** ** 通行密钥**只在这个域名下能用 **，
    ** ** ** 这就是它抗钓鱼的原因 **。

    ⚠️ ** `allowed_origins` **——
    ** ** ** ** 必须精确匹配 **（** RFC 9700 §2.1 **）。

    Returns:
        WebAuthn 服务
    """
    origins = os.environ.get("WEBAUTHN_ALLOWED_ORIGINS", "")
    return WebAuthnService(
        rp_id=os.environ.get("WEBAUTHN_RP_ID", "127.0.0.1"),
        rp_name=os.environ.get("WEBAUTHN_RP_NAME", "ScholarSpace"),
        allowed_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
    )


@cache
def build_totp_service() -> TotpService:
    """组装 TOTP 服务。

    Returns:
        TOTP 服务
    """
    return TotpService()


@cache
def build_mfa_context() -> MfaContext:
    """组装 MFA 上下文。

    Returns:
        MFA 上下文
    """
    return MfaContext(
        repository=build_mfa_repository(),
        challenges=build_webauthn_challenges(),
        webauthn=build_webauthn_service(),
        totp=build_totp_service(),
    )


@cache
def build_consent_repository() -> ConsentRepository:
    """组装同意记录仓储。

    ⚠️ ** 默认是内存实现 **——
    ** ** 生产环境在这里换成真库 **，
    ** ** ** 并且**同意记录要能查**（** 有法律意义 **）。

    Returns:
        同意记录仓储
    """
    return InMemoryConsentRepository()


@cache
def build_invitation_repository() -> InvitationRepository:
    """组装邀请仓储。

    ⚠️ ** 默认是内存实现 **——
    ** ** 生产环境在这里换成真库 **，
    ** ** ** 并且**核销要原子**（** 两个人同时用同一个邀请码 **）。

    Returns:
        邀请仓储
    """
    return InMemoryInvitationRepository()
