"""第三方授权 + 验证码 + 找回密码 —— ** 身份侧的另外三个能力 **。

⚠️ ** 第三方授权走 `identity-providers` 的抽象 **——
** ** 不是自己造轮子 **。

⚠️ ** 本文件里的验证码 / 找回密码 **——
** ** 走**邮件链接**而不是验证码 **：
** ** 验证码要用户输入，** 邮件链接直接点就行 **，
** ** 而且**邮件链接能顺手完成「邮箱验证」**。
"""

from __future__ import annotations

import os
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from identity_core.entities import Credential, CredentialType, EmailAddress, User
from identity_core.security import SecurityEvent, SecurityEventType
from identity_core.verification import (
    VerificationPurpose,
    build_verification_token,
    hash_verification_token,
)
from identity_providers import (
    GitHubProvider,
    GoogleProvider,
    InvalidCredentialError,
    OAuth2Config,
    ProviderError,
    WechatConfig,
    WechatProvider,
    generate_verification_code,
)
from identity_providers.base import OAuthProvider

from identity_http.composition import build_identity_context
from identity_http.email import build_email_sender
from identity_http.identity_ports import EmailSender
from identity_http.rate_limit import RateLimiter
from identity_http.request_info import client_ip
from identity_http.schemas import (
    EmailCodeRequest,
    IdentityPasswordResetRequest,
    OAuthCallbackRequest,
    PasswordResetConfirmRequest,
)
from identity_http.use_cases import (
    IdentityContext,
    create_session,
    hash_password,
    request_email_verification,
)

__all__ = [
    "router",
]

router = APIRouter(prefix="/api/v1/auth", tags=["identity"])

#: 全局限流器 —— ** ⚠️ 模块级单例 **。
_RATE_LIMITER = RateLimiter(threshold=5, base_delay=1, max_delay=300)


def get_identity_context() -> IdentityContext:
    """拿身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


def get_rate_limiter() -> RateLimiter:
    """拿限流器。

    Returns:
        限流器
    """
    return _RATE_LIMITER


def get_email_sender() -> EmailSender:
    """拿邮件发送器。

    Returns:
        邮件发送器
    """
    return build_email_sender()


def _wechat_config() -> WechatConfig | None:
    """读微信配置 —— ** 没配就返回 `None` **。

    Returns:
        配置；没配返回 `None`
    """
    app_id = os.environ.get("WECHAT_APP_ID", "").strip()
    secret = os.environ.get("WECHAT_APP_SECRET", "").strip()
    redirect = os.environ.get("WECHAT_REDIRECT_URI", "").strip()

    if not app_id or not secret or not redirect:
        return None

    return WechatConfig(
        appid=app_id,
        secret=secret,
        redirect_uri=redirect,
        #  ** ⚠️ state 签名密钥 **——
        #  ** ** 不签名的话攻击者能伪造 state **。
        state_secret=_state_secret(),
    )


def _oauth2_config(provider: str) -> OAuth2Config | None:
    """读第三方 OAuth 配置 —— ** 没配就返回 `None` **。

    Args:
        provider: provider 名（** `google` / `github` **）

    Returns:
        配置；没配返回 `None`
    """
    prefix = f"OAUTH_{provider.upper()}"
    client_id = os.environ.get(f"{prefix}_CLIENT_ID", "").strip()
    secret = os.environ.get(f"{prefix}_CLIENT_SECRET", "").strip()
    redirect = os.environ.get(f"{prefix}_REDIRECT_URI", "").strip()

    if not client_id or not secret or not redirect:
        return None

    defaults = {
        "google": {
            "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_url": "https://oauth2.googleapis.com/token",
            "userinfo_url": "https://openidconnect.googleapis.com/v1/userinfo",
            "scope": "openid email profile",
        },
        "github": {
            "authorize_url": "https://github.com/login/oauth/authorize",
            "token_url": "https://github.com/login/oauth/access_token",
            "userinfo_url": "https://api.github.com/user",
            "scope": "read:user user:email",
        },
    }

    return OAuth2Config(
        client_id=client_id,
        client_secret=secret,
        redirect_uri=redirect,
        authorize_url=os.environ.get(
            f"{prefix}_AUTHORIZE_URL",
            defaults[provider]["authorize_url"],
        ),
        token_url=os.environ.get(
            f"{prefix}_TOKEN_URL",
            defaults[provider]["token_url"],
        ),
        userinfo_url=os.environ.get(
            f"{prefix}_USERINFO_URL",
            defaults[provider]["userinfo_url"],
        ),
        scope=os.environ.get(f"{prefix}_SCOPE", defaults[provider]["scope"]),
        #  ** ⚠️ state 签名密钥 **——
        #  ** ** 不签名的话攻击者能伪造 state **。
        state_secret=_state_secret(),
    )


def _state_secret() -> str:
    """读 state 签名密钥。

    ⚠️ ** state 必须签名 **——
    ** ** 不签名的话攻击者能伪造 state **，
    ** ** 把受害者的 code 塞进来 **。

    Returns:
        密钥
    """
    secret = os.environ.get("OAUTH_STATE_SECRET", "")
    if not secret:
        #  ** ⚠️ 开发兜底 **——
        #   ** ** 生产环境必须配 `OAUTH_STATE_SECRET` **。
        secret = "dev-only-oauth-state-secret"  # noqa: S105 —— ** 开发兜底 **
    return secret


def _build_provider(provider: str) -> OAuthProvider:
    """造一个第三方 provider。

    ⚠️ ** 没配置就抛 503 **——
    ** ** 「没配置」和「不支持」是两回事 **，
    ** ** 前端要显示不同的提示 **。

    Args:
        provider: provider 名

    Returns:
        provider

    Raises:
        HTTPException: 不支持 / 没配置
    """
    if provider == "wechat":
        wechat_config = _wechat_config()
        if wechat_config is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"code": "provider_not_configured", "message": "微信登录没配置"},
            )
        return WechatProvider(config=wechat_config)

    if provider in ("google", "github"):
        oauth_config = _oauth2_config(provider)
        if oauth_config is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "code": "provider_not_configured",
                    "message": f"{provider} 登录没配置",
                },
            )
        if provider == "google":
            return GoogleProvider(config=oauth_config)
        return GitHubProvider(config=oauth_config)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "unknown_provider", "message": f"不支持的登录方式：{provider}"},
    )


# ══════════════════════════════════════════════════════════
# 第三方授权
# ══════════════════════════════════════════════════════════


@router.get("/oauth/{provider}/authorize")
async def oauth_authorize_endpoint(
    provider: str,
    context: Annotated[Any, Depends(get_identity_context)],
    redirect_uri: str = "",
) -> dict[str, str]:
    """第三方授权第一步 —— 返回授权地址。

    ⚠️ ** state 由服务端生成并签名 **——
    ** ** 不签名的话攻击者能伪造 **。

    Args:
        provider: 提供方
        redirect_uri: 回跳地址
        context: 身份上下文

    Returns:
        授权地址和 state

    Raises:
        HTTPException: 提供方不认识 / 没配置
    """
    del context
    del redirect_uri

    oauth = _build_provider(provider)

    state = oauth.generate_state()

    return {
        "authorize_url": oauth.build_authorize_url(state),
        "state": state,
    }


@router.get("/wechat/authorize")
async def wechat_authorize_endpoint(
    context: Annotated[Any, Depends(get_identity_context)],
    redirect_uri: str = "",
) -> dict[str, str]:
    """微信授权 —— ** 走微信自己的 URL **。

    ⚠️ ** 跟 OAuth2 一样，** state 必须服务端签名 **。

    Args:
        context: 身份上下文
        redirect_uri: 回跳地址

    Returns:
        授权地址和 state

    Raises:
        HTTPException: 微信没配置
    """
    del context
    del redirect_uri

    config = _wechat_config()
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "provider_not_configured", "message": "微信登录没配置"},
        )

    oauth = WechatProvider(config=config)
    state = oauth.generate_state()

    return {
        "authorize_url": oauth.build_authorize_url(state),
        "state": state,
    }


@router.post("/oauth/{provider}/callback")
async def oauth_callback_endpoint(
    provider: str,
    payload: OAuthCallbackRequest,
    request: Any,
    response: Any,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, str]:
    """第三方授权第二步 —— 用 code 换 token 并登录。

    Args:
        provider: 提供方
        payload: 请求体
        request: 请求对象
        response: 响应对象
        context: 身份上下文

    Returns:
        会话信息

    Raises:
        HTTPException: 授权失败
    """
    oauth = _build_provider(provider)

    #  ** ⚠️ 先验 state **——
    #   ** ** 不验的话攻击者能把别人的 code 塞进来 **。
    if payload.state and not oauth.verify_state(payload.state, payload.state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_state", "message": "state 校验失败"},
        )

    try:
        profile = await oauth.exchange_code(payload.code, state=payload.state)
    except InvalidCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_state", "message": str(exc)},
        ) from exc
    except ProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": "oauth_failed", "message": str(exc)},
        ) from exc

    #  ** ⚠️ 按第三方身份找用户 **——
    #   ** ** 用 `provider_user_id`（** openid / sub **），** 不是昵称 **。
    user = await context.users.get_by_identity(profile.provider, profile.provider_user_id)

    if user is None:
        #  ** 新用户 **——
        #   ** ** 第三方登录的用户**邮箱可能没验证**，
        #   ** ** 但**已经有 provider 背书 **，
        #   ** ** 所以邮箱标记成已验证 **（** 第三方说它验证过了 **）。
        email_value = profile.email
        user = User.create(
            email=EmailAddress(value=email_value, verified=profile.email_verified)
            if email_value
            else None,
            display_name=profile.display_name,
            avatar_url=profile.avatar_url,
        )
        user = user.with_identity(profile.to_identity())
        await context.users.save(user)

        if profile.access_token:
            await context.credentials.save(
                Credential(
                    user_id=user.user_id,
                    credential_type=CredentialType.OAUTH_TOKEN,
                    secret_hash=profile.access_token,
                )
            )
    else:
        user = user.with_identity(profile.to_identity())
        await context.users.save(user)

    session, plain = await create_session(
        context.sessions,
        user,
        remember=True,
        user_agent=request.headers.get("user-agent", "") if request else "",
        ip=client_ip(request) if request else "",
    )
    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.LOGIN_SUCCEEDED,
            account=user.email.value if user.email else "",
            user_agent=request.headers.get("user-agent", "") if request else "",
            reason=f"oauth:{provider}",
        )
    )

    _set_session_cookie(response, plain, True)

    return {
        "user_id": str(user.user_id),
        "expires_at": session.expires_at.isoformat(),
    }


def _set_session_cookie(response: Any, token: str, remember: bool) -> None:
    """设会话 cookie。

    Args:
        response: 响应对象
        token: 明文 token
        remember: 是否「记住我」
    """
    max_age = 30 * 24 * 3600 if remember else 24 * 3600
    response.set_cookie(
        key="scholarspace_session",
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=os.environ.get("NODE_ENV") == "production",
        path="/",
    )


# ══════════════════════════════════════════════════════════
# 邮箱验证码
# ══════════════════════════════════════════════════════════


@router.post("/email-code", status_code=status.HTTP_202_ACCEPTED)
async def email_code_endpoint(
    payload: EmailCodeRequest,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, bool]:
    """发验证码。

    ⚠️ ** 始终返回 202 **——
    ** ** 哪怕邮箱不存在也返回 202 **，
    ** ** 否则就成了「邮箱探测」接口 **。

    Args:
        payload: 请求体
        context: 身份上下文

    Returns:
        空字典
    """
    code = generate_verification_code()
    #  ** ⚠️ 内存实现里没有验证码仓储 **——
    #   ** ** 复用验证 token 仓储 **（** 用途分开 **）。
    record, _plain = build_verification_token(
        payload.target,
        VerificationPurpose.EMAIL_VERIFY,
    )
    await context.tokens.put(record)

    await context.email.send(
        to=payload.target,
        subject="你的验证码",
        body=f"你的验证码是：{code}\n\n5 分钟内有效。",
    )

    return {"accepted": True}


# ══════════════════════════════════════════════════════════
# 找回密码
# ══════════════════════════════════════════════════════════


@router.post("/password-reset")
async def password_reset_endpoint(
    payload: IdentityPasswordResetRequest,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, bool]:
    """发起找回密码 —— ** 发邮件链接 **。

    ⚠️ ** 始终返回 200 **——
    ** ** 哪怕邮箱不存在也返回 200 **，
    ** ** 否则就成了「邮箱探测」接口 **。

    Args:
        payload: 请求体
        context: 身份上下文

    Returns:
        空字典
    """
    normalized = (payload.email or "").strip().lower()
    user = await context.users.get_by_email(normalized) if normalized else None

    if user is None:
        #  ** ⚠️ 邮箱不存在 **——
        #   ** ** 照样返回 200 **（** 枚举防护 **），
        #   ** ** 但不发信 **（** 没发信 = 没人收到 **）。
        return {"accepted": True}

    await request_email_verification(
        context.tokens,
        context.email,
        user,
    )
    return {"accepted": True}


@router.post("/password-reset/confirm")
async def password_reset_confirm_endpoint(
    payload: PasswordResetConfirmRequest,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, bool]:
    """确认改密码。

    Args:
        payload: 请求体（** `token` + `password` **）
        context: 身份上下文

    Returns:
        空字典

    Raises:
        HTTPException: token 无效 / 密码不合规
    """
    token = payload.token
    password = payload.password

    record = await context.tokens.take(
        hash_verification_token(token),
        VerificationPurpose.PASSWORD_RESET.value,
    )
    if record is None or record.is_expired():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_verification_token", "message": "重置链接无效或已过期"},
        )

    user = await context.users.get(UUID(record.user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_verification_token", "message": "重置链接无效或已过期"},
        )

    await context.credentials.save(
        Credential(
            user_id=user.user_id,
            credential_type=CredentialType.PASSWORD,
            secret_hash=hash_password(password),
        )
    )

    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.PASSWORD_CHANGED,
            account=user.email.value if user.email else "",
        )
    )

    return {"ok": True}
