"""MFA 路由 —— ** 注册通行密钥 / 绑定 TOTP / 验证 **。

=====================================================================
⚠️ 这一层很薄
=====================================================================

** 只做四件事 **：
    ① 解析请求（** Pydantic 校验 **）；
    ② 调 application 层（** `identity_http.mfa` **）；
    ③ 包装响应；
    ④ ** 把 `MfaError` 翻成 HTTP 错误 **。

=====================================================================
⚠️ ⚠️ 端点清单
=====================================================================

| 端点 | 干什么 |
|---|---|
| `GET /mfa/methods` | ** 列出已启用的方式 ** |
| `POST /mfa/webauthn/register/begin` | ** 开始注册通行密钥 ** |
| `POST /mfa/webauthn/register/complete` | ** 完成注册 ** |
| `POST /mfa/webauthn/authenticate/begin` | ** 开始登录验证 ** |
| `POST /mfa/webauthn/authenticate/complete` | ** 完成验证 ** |
| `POST /mfa/totp/enroll` | ** 绑定 TOTP ** |
| `POST /mfa/totp/confirm` | ** 确认 TOTP ** |
| `POST /mfa/totp/verify` | ** 验证 TOTP ** |
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from identity_http.composition import (
    build_identity_context,
    build_mfa_context,
)
from identity_http.mfa import (
    MfaContext,
    MfaError,
    authenticate_with_totp,
    authenticate_with_webauthn,
    begin_totp_enrollment,
    begin_webauthn_enrollment,
    complete_totp_enrollment,
    complete_webauthn_enrollment,
    list_mfa_methods,
)
from identity_http.request_info import client_ip
from identity_http.routers.identity_auth import _set_session_cookie
from identity_http.use_cases import (
    IdentityContext,
    create_session,
    hash_token,
)

router = APIRouter(prefix="/api/v1/auth/mfa", tags=["mfa"])

#: identity 自己的会话 cookie 名。
SESSION_COOKIE = "scholarspace_session"


def get_identity_context() -> IdentityContext:
    """拿身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


# ══════════════════════════════════════════════════════════
# 请求模型
# ══════════════════════════════════════════════════════════


class CredentialResponse(BaseModel):
    """前端传来的 `PublicKeyCredential`。

    ⚠️ ** `extra="allow"` **——
    ** ** 浏览器可能多给字段 **，
    ** ** ** 拦住会白屏 **。
    """

    model_config = ConfigDict(extra="allow")


class WebAuthnRegistrationCompleteRequest(BaseModel):
    """完成注册通行密钥的请求。"""

    model_config = ConfigDict(extra="forbid")

    credential: CredentialResponse = Field(description="前端的凭据")
    name: str = Field(default="", max_length=64, description="设备名")


class WebAuthnAuthenticationRequest(BaseModel):
    """通行密钥验证的请求。"""

    model_config = ConfigDict(extra="forbid")

    credential: CredentialResponse = Field(description="前端的凭据")


class TotpEnrollRequest(BaseModel):
    """绑定 TOTP 的请求。"""

    model_config = ConfigDict(extra="forbid")

    account: str = Field(default="", max_length=128, description="账户名")


class MfaCompleteRequest(BaseModel):
    """完成 MFA 的请求。

    ⚠️ ** `challenge` 是登录时发的那个 **——
    ** ** ** 用完就作废 **。
    """

    model_config = ConfigDict(extra="forbid")

    challenge: str = Field(min_length=8, max_length=128, description="MFA 挑战")
    method: str = Field(default="totp", description="验证方式：totp / webauthn")
    code: str = Field(default="", max_length=16, description="TOTP 验证码")
    credential: CredentialResponse | None = Field(default=None, description="通行密钥凭据")


class TotpConfirmRequest(BaseModel):
    """确认 TOTP 的请求。"""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=8, description="App 上的 6 位码")


# ══════════════════════════════════════════════════════════
# 依赖
# ══════════════════════════════════════════════════════════


async def get_current_user_id(
    request: Request,
    context: Annotated[Any, Depends(get_identity_context)],
) -> str:
    """取当前登录的用户 ID。

    ⚠️ ** 从会话 cookie 查 **——
    ** ** ** 没登录就是 401 **。

    ⚠️ ** 为什么不用中间件塞 `request.state` **——
    ** ** ** 中间件**只做粗筛 **（** 看有没有 cookie **），
    ** ** ** 真正的校验在依赖里做 **，
    ** ** ** 这样「每个端点自己声明要登录」更清楚 **。

    Args:
        request: 请求对象
        context: 身份上下文

    Returns:
        用户 ID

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

    return str(session.user_id)


# ══════════════════════════════════════════════════════════
# 端点
# ══════════════════════════════════════════════════════════


@router.get("/methods")
async def list_methods(
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """列出已启用的二次验证方式。

    Args:
        user_id: 用户 ID

    Returns:
        方式列表
    """
    methods = await list_mfa_methods(build_mfa_context(), user_id)
    return {"methods": methods}


@router.post("/webauthn/register/begin")
async def register_begin(
    request: Request,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """开始注册通行密钥。

    Args:
        request: 请求对象
        user_id: 用户 ID

    Returns:
        `PublicKeyCredentialCreationOptions`
    """
    email = str(getattr(request.state, "email", "") or "")
    try:
        return await begin_webauthn_enrollment(
            build_mfa_context(),
            user_id=user_id,
            username=email or user_id,
            display_name=str(getattr(request.state, "display_name", "") or email),
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/webauthn/register/complete")
async def register_complete(
    payload: WebAuthnRegistrationCompleteRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """完成注册通行密钥。

    Args:
        payload: 请求体
        user_id: 用户 ID

    Returns:
        凭据信息
    """
    try:
        credential = await complete_webauthn_enrollment(
            build_mfa_context(),
            user_id=user_id,
            response=payload.credential.model_dump(),
            name=payload.name,
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return {
        "credential_id": credential.credential_id,
        "name": credential.name,
        "transports": list(credential.transports),
    }


@router.post("/webauthn/authenticate/begin")
async def authenticate_begin(
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """开始通行密钥验证。

    Args:
        user_id: 用户 ID

    Returns:
        `PublicKeyCredentialRequestOptions`
    """
    context = build_mfa_context()
    secret = await context.repository.get(user_id)
    credential_ids = tuple(
        c.credential_id for c in (secret.webauthn_credentials if secret else ())
    )
    challenge = context.webauthn.generate_challenge()
    await context.challenges.put(challenge, user_id, purpose="authenticate")

    options = context.webauthn.authentication_options(
        challenge=challenge,
        credential_ids=credential_ids,
    )
    options["challenge"] = challenge
    return options


@router.post("/webauthn/authenticate/complete")
async def authenticate_complete(
    payload: WebAuthnAuthenticationRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """完成通行密钥验证。

    Args:
        payload: 请求体
        user_id: 用户 ID

    Returns:
        空（** 验证通过就说明对了 **）
    """
    try:
        await authenticate_with_webauthn(
            build_mfa_context(),
            user_id=user_id,
            response=payload.credential.model_dump(),
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return {"ok": True}


@router.post("/totp/enroll")
async def totp_enroll(
    payload: TotpEnrollRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """绑定 TOTP（** 第一步 **——** 生成密钥 **）。

    ⚠️ ** 返回密钥和 URI **——
    ** ** ** 前端显示二维码让用户扫 **。

    Args:
        payload: 请求体
        user_id: 用户 ID

    Returns:
        密钥和 URI
    """
    try:
        return await begin_totp_enrollment(
            build_mfa_context(),
            user_id=user_id,
            account=payload.account,
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/totp/confirm")
async def totp_confirm(
    payload: TotpConfirmRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """确认 TOTP（** 第二步 **——** 校验那个码 **）。

    ⚠️ ** 校验通过才启用 **。

    Args:
        payload: 请求体
        user_id: 用户 ID

    Returns:
        空
    """
    try:
        await complete_totp_enrollment(
            build_mfa_context(),
            user_id=user_id,
            code=payload.code,
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return {"ok": True}


@router.post("/totp/verify")
async def totp_verify(
    payload: TotpConfirmRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
) -> dict[str, Any]:
    """验证 TOTP。

    Args:
        payload: 请求体
        user_id: 用户 ID

    Returns:
        空
    """
    try:
        await authenticate_with_totp(
            build_mfa_context(),
            user_id=user_id,
            code=payload.code,
        )
    except MfaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return {"ok": True}


@router.post("/complete")
async def mfa_complete(
    payload: MfaCompleteRequest,
    request: Request,
    response: Response,
    context: Annotated[Any, Depends(get_identity_context)],
) -> dict[str, Any]:
    """完成 MFA —— ** 换正式会话 **。

    ⚠️ ** 流程 **：
    1. ** ** 登录时密码对了 **⇒ ** 后端发了 `mfa_challenge` **；
    2. ** ** 前端带着 challenge 去验证 **；
    3. ** ** 这里校验 challenge **——** ** 一次性 **；
    4. ** ** 过了才发正式会话 cookie **。

    ⚠️ ** ⚠️ 没发 cookie 之前 **，「密码对了」**不算登录 **。

    Args:
        payload: 请求体
        request: 请求对象
        response: 响应对象
        context: 身份上下文

    Returns:
        会话信息

    Raises:
        HTTPException: 挑战无效 / 验证失败
    """
    mfa_context = build_mfa_context()

    taken = await mfa_context.challenges.take(payload.challenge)
    if taken is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "mfa_challenge_expired", "message": "挑战无效或已用过"},
        )

    user_id, purpose = taken
    if purpose != "login":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "mfa_challenge_invalid", "message": "挑战用途不对"},
        )

    try:
        await _verify_mfa(mfa_context, payload, user_id)
    except MfaError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    #  ⚠️ ⚠️ 验证过了 **才** 建会话 ⚠⚠️
    user = await context.users.get(UUID(user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "用户不存在"},
        )

    session, plain = await create_session(
        context.sessions,
        user,
        remember=True,
        user_agent=request.headers.get("user-agent", ""),
        ip=client_ip(request),
    )
    _set_session_cookie(response, plain, True)

    return {
        "user_id": str(session.user_id),
        "expires_at": session.expires_at.isoformat(),
    }


async def _verify_mfa(
    mfa_context: MfaContext,
    payload: MfaCompleteRequest,
    user_id: str,
) -> None:
    """按方式验证 MFA（** 内部 **）。

    Args:
        mfa_context: MFA 上下文
        payload: 请求体
        user_id: 用户 ID

    Raises:
        MfaError: 验证失败
    """
    if payload.method == "webauthn":
        if payload.credential is None:
            raise MfaError("mfa_invalid_response", "缺少通行密钥凭据", 400)
        await authenticate_with_webauthn(
            mfa_context,
            user_id=user_id,
            response=payload.credential.model_dump(),
        )
        return

    if not payload.code:
        raise MfaError("mfa_invalid_code", "缺少验证码", 400)
    await authenticate_with_totp(
        mfa_context,
        user_id=user_id,
        code=payload.code,
    )
