"""身份侧认证路由 —— 注册 / 登录 / 邮箱验证 / 会话 / 应用门户。

⚠️ 这一层**很薄** —— 只做四件事：
    ① 解析请求（Pydantic 校验）
    ② 调 application 层（用例）
    ③ 包装响应
    ④ ** 限流 + 安全事件 **（** 横切关注点 **）

⚠️ 业务逻辑在 `use_cases`，领域规则在 `identity_core`。

⚠️ ** 为什么不用旧的 `/api/identity/*` 那套前缀 **——
** ** 那是站侧的接口（** 签发的是「站本地会话」**）；
** ** 这里是 identity 侧的接口（** 签发的是「identity 自己的会话」**）。
** ** 两者生命周期不同，** 不能混在一个前缀下 **。
"""

from __future__ import annotations

import os
import secrets
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from identity_core.security import SecurityEvent, SecurityEventType
from identity_providers import BcryptHasher

from identity_http.access import build_role_provider
from identity_http.applications import build_applications
from identity_http.composition import (
    build_identity_context,
    build_invitation_repository,
    build_mfa_repository,
    build_repositories,
    build_webauthn_challenges,
)
from identity_http.email import build_email_sender
from identity_http.identity_ports import EmailSender
from identity_http.rate_limit import RateLimiter
from identity_http.registration import (
    RegistrationContext,
    RegistrationPolicy,
    build_registration_policy,
    check_registration,
)
from identity_http.request_info import client_ip
from identity_http.schemas import (
    IdentitySignInRequest,
    IdentitySignUpRequest,
)
from identity_http.storage.in_memory import (
    InMemoryCredentialRepository,
    InMemoryUserRepository,
)
from identity_http.use_cases import (
    AuthenticationError,
    IdentityContext,
    SignInRequest,
    create_session,
    hash_token,
    sign_in,
    sign_out,
    sign_up,
    verify_email,
)

__all__ = [
    "get_identity_context",
    "get_rate_limiter",
    "router",
]

router = APIRouter(prefix="/api/v1/auth", tags=["identity"])

#: 会话 cookie 名 —— ** HttpOnly + SameSite=lax **。
SESSION_COOKIE = "scholarspace_session"

#: 全局限流器 —— ** ⚠️ 模块级单例 **。
#: ** ** 内存实现有状态（** 桶记着连续失败次数 **）**，
#: ** ** 每次请求新建一个的话，** 限流等于没限 **。
_RATE_LIMITER = RateLimiter(threshold=5, base_delay=1, max_delay=300)


# ══════════════════════════════════════════════════════════
# 依赖注入
#
# ⚠️ 默认是内存实现 —— 生产环境覆盖这些依赖换成 PostgreSQL 实现。
#    这就是「端口在应用层，实现在基础设施层」的价值：
#    路由代码一行都不用改。
# ══════════════════════════════════════════════════════════


def get_user_repository() -> InMemoryUserRepository:
    """拿用户仓储。

    Returns:
        用户仓储
    """
    return build_repositories().users


def get_credential_repository() -> InMemoryCredentialRepository:
    """拿凭证仓储。

    Returns:
        凭证仓储
    """
    return build_repositories().credentials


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


def get_registration_policy() -> RegistrationPolicy:
    """拿注册策略 —— ** 「谁能注册」**。

    Returns:
        注册策略
    """
    return build_registration_policy()


def get_registration_context() -> RegistrationContext:
    """拿注册上下文。

    Returns:
        注册上下文
    """
    return RegistrationContext(
        policy=get_registration_policy(),
        invitations=build_invitation_repository(),
    )


def _set_session_cookie(response: Response, token: str, remember: bool) -> None:
    """设会话 cookie。

    ⚠️ ** HttpOnly ** —— ** XSS 偷不走 **。
    ⚠️ ** SameSite=lax ** —— ** 防 CSRF **。
    ⚠️ ** `secure` 只在生产开 **——** ** 本地是 http，开了 cookie 就发不出去了 **。

    Args:
        response: 响应对象
        token: 明文 token
        remember: 是否「记住我」
    """
    max_age = 30 * 24 * 3600 if remember else 24 * 3600
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=os.environ.get("NODE_ENV") == "production",
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    """清会话 cookie。

    Args:
        response: 响应对象
    """
    response.delete_cookie(key=SESSION_COOKIE, path="/")


# ══════════════════════════════════════════════════════════
# 注册
# ══════════════════════════════════════════════════════════


@router.get("/registration")
async def registration_mode_endpoint(
    policy: Annotated[Any, Depends(get_registration_policy)],
) -> dict[str, object]:
    """现在「谁能注册」—— ** 给前端看的 **。

    ⚠️ ** ⚠️ 前端要靠这个**决定显示什么 **——
    ** ** ** ** 比如「要不要显示邀请码输入框」**。

    ⚠️ ** ⚠️ ** 这只是「提示」**——
    ** ** ** ** 真正的判断在**注册接口**里 **，
    ** ** ** ** ** 前端说「不用邀请码」**不代表真的不用 **。

    Args:
        policy: 注册策略

    Returns:
        描述
    """
    return dict(policy.describe())


@router.post("/sign-up")
async def sign_up_endpoint(
    payload: IdentitySignUpRequest,
    request: Request,
    context: Annotated[Any, Depends(get_identity_context)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
    registration: Annotated[Any, Depends(get_registration_context)],
) -> dict[str, str]:
    """邮箱 + 密码注册 —— ** ⚠️ 消除账号枚举 **。

    ⚠️ ** 不建会话、不设 cookie **——
    ** ** 用户必须先去邮箱点验证链接 **。

    ⇒ 邮箱是新的 / 已注册的，** 响应完全一样 **。

    Args:
        payload: 请求体
        request: 请求对象
        context: 身份上下文
        limiter: 限流器
        registration: 注册上下文

    Returns:
        「请查收邮件」

    Raises:
        HTTPException: 邮箱格式不对 / 密码不合规 / 被限流 / 注册已关闭 / 邀请码不对
    """
    #  ⚠️ ⚠️ ⚠️ 注册模式先判 ⚠⚠️ ⚠═
    #   ** 「完全关闭」**优先于**「邀请码对不对」**。
    #   ** ⇒ ** 限流之前就拒 **——
    #   ** ** ** 不该给「不开放注册」的站**消耗限流额度 **。
    registration_decision = await check_registration(
        registration,
        invite_code=payload.invite_code or "",
    )
    if not registration_decision.allowed:
        raise HTTPException(
            status_code=registration_decision.status_code,
            detail={
                "code": registration_decision.code,
                "message": registration_decision.message,
            },
        )

    ip = client_ip(request)
    account = (payload.email or "").strip().lower()

    decision = await limiter.check(ip, account)
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "rate_limited", "message": "尝试次数过多，请稍后再试"},
            headers={"Retry-After": str(decision.retry_after)},
        )

    try:
        result = await sign_up(
            context,
            address=account,
            password=payload.password or "",
            display_name=payload.display_name or "",
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    await limiter.record_success(ip, account)
    return {"message_key": result.message_key}


# ══════════════════════════════════════════════════════════
# 邮箱验证
# ══════════════════════════════════════════════════════════


@router.get("/email-verify")
async def email_verify_endpoint(
    token: Annotated[str, Query(description="验证 token")],
    context: Annotated[Any, Depends(get_identity_context)],
) -> RedirectResponse:
    """用邮件里的 token 验证邮箱 —— ** 验证通过才建会话 **。

    ⚠️ ** 用 303 重定向 **——
    ** ** [RFC 9700 §4.12](https://datatracker.ietf.org/doc/html/rfc9700)：
    ** ** 带用户凭证的重定向不能用 307 **，
    ** ** 303 才会把 POST 改写成 GET **。

    Args:
        token: 明文 token
        context: 身份上下文

    Returns:
        重定向到门户

    Raises:
        HTTPException: token 无效 / 过期
    """
    try:
        user = await verify_email(context, token)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    #  ** 验证通过才建会话 **。
    _session, plain = await create_session(context.sessions, user, remember=True)

    origin = os.environ.get("NEXT_PUBLIC_SITE_ORIGIN", "http://127.0.0.1:3111")
    redirect = RedirectResponse(url=f"{origin.rstrip('/')}/", status_code=303)

    #  ** ⚠️ cookie 要设在 `redirect` 上，不是注入的 `response` 上 **——
    #  ** ** FastAPI 直接返回 `Response` 对象时，
    #  ** ** 注入的 `response` 参数会被忽略 **。
    _set_session_cookie(redirect, plain, True)

    return redirect


# ══════════════════════════════════════════════════════════
# 登录
# ══════════════════════════════════════════════════════════


@router.post("/sign-in")
async def sign_in_endpoint(
    payload: IdentitySignInRequest,
    request: Request,
    response: Response,
    context: Annotated[Any, Depends(get_identity_context)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> dict[str, Any]:
    """邮箱 + 密码登录。

    ⚠️ ** 有指数退避的限流 **——
    ** ** 连续失败 5 次开始锁，** 1 秒 → 2 秒 → 4 秒… **。

    Args:
        payload: 请求体
        request: 请求对象
        response: 响应对象
        context: 身份上下文
        limiter: 限流器

    Returns:
        会话信息

    Raises:
        HTTPException: 登录失败 / 被限流
    """
    ip = client_ip(request)
    account = (payload.email or "").strip().lower()
    user_agent = request.headers.get("user-agent", "")

    decision = await limiter.check(ip, account)
    if not decision.allowed:
        await context.events.record(
            _suspicious_event(account, ip, user_agent, decision.retry_after)
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "rate_limited", "message": "尝试次数过多，请稍后再试"},
            headers={"Retry-After": str(decision.retry_after)},
        )

    try:
        session, plain = await sign_in(
            context,
            SignInRequest(
                address=account,
                password=payload.password or "",
                remember=True,
                user_agent=user_agent,
                ip=ip,
            ),
            _verify_password,
        )
    except AuthenticationError as exc:
        if exc.code != "email_not_verified":
            await limiter.record_failure(ip, account)
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    await limiter.record_success(ip, account)

    #  ⚠️ ⚠️ ⚠️ MFA 闸门 ⚠⚠️ ⚠═
    #   ** 密码对了 **不等于** 登录成功 **——
    #   ** ** 开了二次验证的用户 **还要再验一道 **。
    #
    #   ** ⇒ 这里**先不发会话** **，
    #   ** ** 改发一个「需要 MFA」的挑战 **，
    #   ** ** 前端拿到挑战去走 MFA **，
    #   ** ** 过了再换正式会话 **。
    if await _mfa_required(session.user_id):
        mfa_challenge = await _issue_mfa_challenge(session.user_id)
        return {
            "mfa_required": "true",
            "mfa_challenge": mfa_challenge,
            "user_id": str(session.user_id),
            #  ** ⚠️ ⚠️ ⚠️ 已启用的方式 **
            #   ** ** **必须在这里返回 **——
            #   ** ** 因为 MFA 闸门**没发 cookie** **，
            #   ** ** 前端**没法用会话去问 `/mfa/methods`** **。
            "mfa_methods": await _mfa_methods(session.user_id),
        }
    _set_session_cookie(response, plain, True)

    return {
        "user_id": str(session.user_id),
        "expires_at": session.expires_at.isoformat(),
    }


def _verify_password(raw: str, stored: str) -> bool:
    """校验密码。

    ⚠️ ** 签名跟用例层一致 **（** 用户提交的密码 ** 传过来 **）**。
    ⚠️ ** 但用例层拿到的是「哈希」**——
    ** ** 这里做的是「哈希 → 比对」**。

    Args:
        raw: 用户提交的密码
        stored: 存的哈希

    Returns:
        对得上返回 `True`
    """
    if not stored:
        #  ** 账号不存在时也要走一次哈希 **——
        #   ** ** 否则「存在的账号」明显更快 **（** 时序泄露 **）。
        BcryptHasher().hash(raw)
        return False
    return BcryptHasher().verify(raw, stored)


def _suspicious_event(account: str, ip: str, user_agent: str, retry_after: int) -> Any:
    """造一个「可疑请求」事件。

    Args:
        account: 账号
        ip: 客户端 IP
        user_agent: 客户端 UA
        retry_after: 还要等几秒

    Returns:
        安全事件
    """
    return SecurityEvent(
        event_type=SecurityEventType.SUSPICIOUS_REQUEST,
        account=account,
        ip=ip,
        user_agent=user_agent,
        reason=f"被限流（还要等 {retry_after} 秒）",
    )


# ══════════════════════════════════════════════════════════
# 会话
# ══════════════════════════════════════════════════════════


@router.get("/session/me")
async def session_me_endpoint(
    request: Request,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, str]:
    """当前登录的人是谁。

    Args:
        request: 请求对象
        context: 身份上下文

    Returns:
        用户信息

    Raises:
        HTTPException: 没登录
    """
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    session = await context.sessions.get_by_token_hash(hash_token(token))
    if session is None or session.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    user = await context.users.get(session.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    return {
        "user_id": str(user.user_id),
        "email": user.email.value if user.email else "",
        "display_name": user.display_name or "",
        "email_verified": str(user.has_verified_email).lower(),
    }


@router.post("/sign-out")
async def sign_out_endpoint(
    request: Request,
    response: Response,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, bool]:
    """退出登录。

    Args:
        request: 请求对象
        response: 响应对象
        context: 身份上下文

    Returns:
        是否确实退出了
    """
    token = request.cookies.get(SESSION_COOKIE, "")
    signed_out = await sign_out(context.sessions, token) if token else False
    _clear_session_cookie(response)
    return {"signed_out": signed_out}


# ══════════════════════════════════════════════════════════
# 应用门户
# ══════════════════════════════════════════════════════════


@router.get("/applications")
async def applications_endpoint(
    request: Request,
    context: Annotated[Any, Depends(get_identity_context)],
) -> list[dict[str, object]]:
    """门户要渲染的应用列表。

    ⚠️ ** 必须登录** —— ** 否则就暴露了「我们有哪些站」**。

    Args:
        request: 请求对象
        context: 身份上下文

    Returns:
        应用列表

    Raises:
        HTTPException: 没登录
    """
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    session = await context.sessions.get_by_token_hash(hash_token(token))
    if session is None or session.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    #  ** ⚠️ 角色过滤等 Policy/Binding 做完再接 **——
    #  ⚠️ ⚠️ ⚠️ 角色过滤 ⚠⚠️ ⚠═
    #   ** 角色**在组装仓**（** ADR-0017 **）**，
    #   ** 这里去问它 **。
    #   ** ** 拿不到就当「没有角色」**——** ** 保守 **。
    roles = await build_role_provider().roles_of(str(session.user_id))
    registry = build_applications()

    return [app.to_dict() for app in registry.visible_to(roles)]


# ══════════════════════════════════════════════════════════
# MFA 闸门
# ══════════════════════════════════════════════════════════


async def _mfa_required(user_id: UUID) -> bool:
    """这个用户开了二次验证吗。

    ⚠️ ** 没开就跳过 **——
    ** ** ** 绝大多数用户不会开 **，
    ** ** ** **每次登录都问一遍会烦死 **。

    Args:
        user_id: 用户 ID

    Returns:
        开了返回 `True`
    """
    secret = await build_mfa_repository().get(str(user_id))
    return secret is not None and secret.enabled


async def _issue_mfa_challenge(user_id: UUID) -> str:
    """发一个「MFA 挑战」。

    ⚠️ ** 挑战是**一次性的** **——
    ** ** ** 存在 challenge 仓储里 **，
    ** ** ** 验证完就删 **。

    Args:
        user_id: 用户 ID

    Returns:
        挑战
    """
    challenge = secrets.token_urlsafe(32)
    await build_webauthn_challenges().put(challenge, str(user_id), purpose="login")
    return challenge


async def _mfa_methods(user_id: UUID) -> list[str]:
    """列这个用户已启用的二次验证方式（** 内部 **）。

    ⚠️ ** 登录响应里要带它 **——
    ** ** 因为 MFA 闸门**没发 cookie** **，
    ** ** 前端**没法用会话去问 `/mfa/methods`** **。

    Args:
        user_id: 用户 ID

    Returns:
        方式列表
    """
    secret = await build_mfa_repository().get(str(user_id))
    if secret is None:
        return []
    return [str(method) for method in secret.methods()]
