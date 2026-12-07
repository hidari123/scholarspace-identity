"""跨站授权路由 —— **「一次登录，全站通行」**。

=====================================================================
三个端点
=====================================================================

| 端点 | 谁调 | 干什么 |
|---|---|---|
| `GET /api/v1/auth/session/authorize` | ** 浏览器 **（** 站发起的 302 **）| 申请过站票 |
| `POST /api/v1/auth/session/exchange` | ** 站的服务端 ** | 拿票换身份 |
| `POST /api/v1/auth/session/verify` | ** 站的服务端 ** | 备用校验 |

=====================================================================
为什么 authorize 是 GET + 302
=====================================================================

** 因为它**本质上是个跳转 **——
** 浏览器直接跳过去，** 不需要前端 JS **。

```
浏览器 → GET /session/authorize?client_id=paper&redirect_uri=...&state=...
   ↓
identity 有登录态？
   ├─ 有 → 302 Location: {redirect_uri}?code=xxx&state=xxx
   └─ 没 → 302 Location: /?redirect_uri=...&state=...   ← 显示登录页
```

** ⇒ 前端只需要「跳过去」，** 剩下的 identity 说了算 **。
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from identity_http.composition import build_cross_site_context, build_identity_context
from identity_http.cross_site_use_cases import (
    AuthorizeRequest,
    CrossSiteError,
    ExchangeRequest,
    VerifyRequest,
    authorize_cross_site,
    exchange_authorization_code,
    verify_site_session,
)

__all__ = ["get_cross_site_context", "router"]

router = APIRouter(prefix="/api/v1/auth/session", tags=["cross-site"])


class _StrictModel(BaseModel):
    """严格模式的基类。"""

    model_config = ConfigDict(extra="forbid")


class ExchangePayload(_StrictModel):
    """换票请求体。"""

    code: str = Field(description="授权码")
    client_id: str = Field(description="站的 client id")
    client_secret: str = Field(description="站的 client secret")
    redirect_uri: str = Field(description="回调地址（** 要跟申请时一致 **）")
    state: str = Field(default="", description="站自己生成的 state（** 原样带回 **）")


class VerifyPayload(_StrictModel):
    """校验请求体。"""

    client_id: str = Field(description="站的 client id")
    client_secret: str = Field(description="站的 client secret")
    user_id: str = Field(description="要校验的用户 id")


class SessionGrantResponse(_StrictModel):
    """授权结果。"""

    user_id: str = Field(description="用户 ID")
    display_name: str = Field(default="", description="昵称")
    email: str = Field(default="", description="邮箱")
    roles: list[str] = Field(default_factory=list, description="角色列表")
    expires_in: int = Field(default=0, description="授权码还能用多久（秒）")


class AuthorizeResponse(_StrictModel):
    """授权地址的响应（** 给不想用 302 的调用方 **）。"""

    authorization_url: str = Field(description="授权地址")
    requires_login: bool = Field(default=False, description="是否需要先登录")
    state: str = Field(default="", description="防 CSRF 的 state")


def get_cross_site_context() -> Any:
    """拿到跨站用例上下文。

    ** 接口层不许 import 基础设施层 **——
    ** 路由只认「一个能拿到上下文的依赖」**。

    Returns:
        跨站上下文
    """
    return build_cross_site_context()


def get_identity_context() -> Any:
    """拿到身份用例上下文（** 查 identity 自己的会话 **）。

    Returns:
        身份上下文
    """
    return build_identity_context()


class AuthorizeQuery:
    """授权请求的查询参数。

    ** ⚠️ 打包成一个依赖 **——
    ** ** 端点的参数超过 5 个会触发 `PLR0913` **，
    ** ** 而且参数一多就容易传错顺序 **。
    """

    def __init__(
        self,
        client_id: Annotated[str, Query(description="站的 client id")],
        redirect_uri: Annotated[str, Query(description="回调地址")],
        state: Annotated[str, Query(description="站自己生成的 state")] = "",
    ) -> None:
        """记录三个查询参数。

        Args:
            client_id: 站的 client id
            redirect_uri: 回调地址
            state: 站生成的 state
        """
        self.client_id = client_id
        self.redirect_uri = redirect_uri
        self.state = state


def get_users() -> Any:
    """拿到用户仓储（** 换票时要把「用户是谁」一起给站 **）。

    Returns:
        用户仓储
    """
    return build_identity_context().users


def get_sessions() -> Any:
    """拿到会话仓储（** 查 identity 自己的登录态 **）。

    ** 单独一个依赖 **——
    ** 端点的参数就少了一个 **，** 不会触发 `PLR0913` **。

    Returns:
        会话仓储
    """
    return build_identity_context().sessions


def _to_http_error(error: CrossSiteError) -> HTTPException:
    """把用例错误变成 HTTP 错误。

    ** ⚠️ 错误码是跨端契约 **——
    ** 前端按 `code` 映射 i18n key **。

    Args:
        error: 用例错误

    Returns:
        HTTP 异常
    """
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": error.code, "message": error.message},
    )


@router.get("/authorize", response_model=AuthorizeResponse)
async def authorize_endpoint(
    request: Request,
    query: Annotated[AuthorizeQuery, Depends()],
    context: Annotated[Any, Depends(get_cross_site_context)] = None,
    sessions: Annotated[Any, Depends(get_sessions)] = None,
) -> AuthorizeResponse:
    """申请一张过站票。

    ** 浏览器直接跳过来 **——
    ** identity 自己决定「发码」还是「先登录」**。

    Args:
        request: HTTP 请求
        query: 查询参数
        context: 跨站上下文
        sessions: 会话仓储

    Returns:
        授权结果

    Raises:
        HTTPException: client 没注册 / redirect_uri 不在白名单
    """
    try:
        result = await authorize_cross_site(
            context,
            sessions,
            AuthorizeRequest(
                client_id=query.client_id,
                redirect_uri=query.redirect_uri,
                state=query.state,
                session_token=request.cookies.get("scholarspace_session"),
            ),
        )
    except CrossSiteError as error:
        raise _to_http_error(error) from error

    if result.authorization_code:
        #  ** 有登录态 **——** 直接跳回去 **。
        return AuthorizeResponse(
            authorization_url=result.redirect_url,
            requires_login=False,
            state=result.state,
        )

    #  ** 没登录态 **——
    #   ** 跳到登录页 **，** 带上「登录完去哪儿」**。
    login_url = (
        f"/?redirect_uri={query.redirect_uri}"
        f"&state={query.state}"
        f"&client_id={query.client_id}"
    )
    return AuthorizeResponse(
        authorization_url=login_url,
        requires_login=True,
        state=query.state,
    )


@router.post("/exchange", response_model=SessionGrantResponse)
async def exchange_endpoint(
    payload: ExchangePayload,
    context: Annotated[Any, Depends(get_cross_site_context)],
    users: Annotated[Any, Depends(get_users)],
) -> SessionGrantResponse:
    """拿授权码换身份。

    ** ⚠️ 只有站的服务端能调 **——
    ** ** client_secret 不能进浏览器 **。

    Args:
        payload: 换票请求
        context: 跨站上下文
        users: 用户仓储

    Returns:
        授权结果

    Raises:
        HTTPException: 授权码无效 / secret 不对 / redirect 不匹配
    """
    try:
        grant = await exchange_authorization_code(
            context,
            users,
            ExchangeRequest(
                code=payload.code,
                client_id=payload.client_id,
                client_secret=payload.client_secret,
                redirect_uri=payload.redirect_uri,
                state=payload.state,
            ),
        )
    except CrossSiteError as error:
        raise _to_http_error(error) from error

    return SessionGrantResponse(
        user_id=grant.user_id,
        display_name=grant.display_name,
        email=grant.email,
        roles=list(grant.roles),
        expires_in=grant.expires_in,
    )


@router.post("/verify", response_model=SessionGrantResponse)
async def verify_endpoint(
    payload: VerifyPayload,
    context: Annotated[Any, Depends(get_cross_site_context)],
) -> SessionGrantResponse:
    """校验身份（** 备用路径 **）。

    ** ⚠️ 正常情况下站自己查本地会话就够了 **——
    ** ** 只有「站不想存会话」时才走这里 **。

    Args:
        payload: 校验请求
        context: 跨站上下文

    Returns:
        授权结果

    Raises:
        HTTPException: client 没注册 / secret 不对
    """
    try:
        grant = await verify_site_session(
            context,
            VerifyRequest(
                client_id=payload.client_id,
                client_secret=payload.client_secret,
                user_id=payload.user_id,
            ),
        )
    except CrossSiteError as error:
        raise _to_http_error(error) from error

    return SessionGrantResponse(
        user_id=grant.user_id,
        display_name=grant.display_name,
        email=grant.email,
        roles=list(grant.roles),
        expires_in=grant.expires_in,
    )
