"""跨站授权路由 —— **「一次登录，全站通行」**。

=====================================================================
⚠️ 这个仓的身份服务跟组装仓是两个东西
=====================================================================

** 组装仓 `packages/services/auth` 的 `cross_site` 路由 **——
** ** 是「identity 服务」那侧 **，
** ** 负责「发过站票」和「换票」**。

** 这里的 `cross_site` 路由 **——
** ** 是「站」这侧 **，
** ** 负责「收过站票 → 建本站的会话」**。

** ⇒ 两边是一对 **：
```
identity 服务（组装仓）              站（identity 仓 / 其它站）
─────────────────────              ─────────────────────────────
GET  /session/authorize      →     浏览器跳过来申请过站票
POST /session/exchange       ←     站的服务端拿 code 换身份
                                      ↓
POST /session/callback       →     建本站会话 + 下发 cookie
```

=====================================================================
⚠️ 为什么 client_secret 只能在服务端用
=====================================================================

** 任何拿到 secret 的人都能冒名换票 **——
** ** 所以这个端点**只能**由站的服务端调 **。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from functools import cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from identity_http.cross_site_session import (
    SESSION_COOKIE_NAME,
    build_session_cookie,
    create_site_session,
    format_set_cookie,
    resolve_site_session,
)
from identity_http.storage.in_memory import InMemorySessionRepository

__all__ = [
    "get_session_repository",
    "router",
]

router = APIRouter(prefix="/api/identity/session", tags=["cross-site"])


# ══════════════════════════════════════════════════════════
# 依赖注入
# ══════════════════════════════════════════════════════════


@cache
def get_session_repository() -> InMemorySessionRepository:
    """拿到会话仓储。

    ⚠️ **默认是内存实现** —— 生产环境覆盖这个依赖换成 PostgreSQL 实现。
    ⚠️ **用模块级单例** —— 内存实现有状态，
    每次请求新建一个的话，**刚建的会话就没了**。

    Returns:
        会话仓储
    """
    return InMemorySessionRepository()


# ══════════════════════════════════════════════════════════
# 数据模型
# ══════════════════════════════════════════════════════════


class _StrictModel(BaseModel):
    """严格模式的基类 —— 多余字段直接 422。"""

    model_config = ConfigDict(extra="forbid")


class CallbackRequest(_StrictModel):
    """跨站回调的请求体。

    ⚠️ **换票在站的服务端做完** —— 站拿 code 跟 identity 换了身份，
    再把结果告诉本站的后端建会话。
    """

    #: identity 换来的用户 id。
    user_id: str = Field(description="用户 ID")
    #: 用户昵称。
    display_name: str = Field(default="", description="昵称")
    #: 用户邮箱。
    email: str = Field(default="", description="邮箱")
    #: 角色列表。
    roles: list[str] = Field(default_factory=list, description="角色列表")


class RevokePayload(_StrictModel):
    """退出通知的请求体。

    ⚠️ **identity 发的「退出所有设备」通知 **。
    """

    #: 事件类型 —— ** `identity.user_logged_out` **。
    event_type: str = Field(default="", description="事件类型")
    #: 用户 id —— ** 这些会话要作废 **。
    user_id: str = Field(description="用户 ID")
    #: 退出范围。
    scope: str = Field(default="all", description="退出范围")
    #: 发生时间。
    occurred_at: str = Field(default="", description="发生时间")


class SessionResponse(_StrictModel):
    """会话信息。"""

    user_id: str = Field(description="用户 ID")
    display_name: str = Field(default="", description="昵称")
    email: str = Field(default="", description="邮箱")
    roles: list[str] = Field(default_factory=list, description="角色列表")


# ══════════════════════════════════════════════════════════
# 端点
# ══════════════════════════════════════════════════════════


@router.post("/callback", response_model=SessionResponse)
async def callback_endpoint(
    payload: CallbackRequest,
    request: Request,
    response: Response,
    repository: Annotated[Any, Depends(get_session_repository)],
) -> SessionResponse:
    """跨站回调 —— **建本站的会话 + 下发 cookie**。

    **流程** ——
    ```
    ① 站的服务端已经拿 code 跟 identity 换了身份
    ② 站把 user_id 告诉本站后端（** 就是这个端点 **）
    ③ 本站建会话 → 下发 cookie
    ```

    Args:
        payload: 回调数据
        request: HTTP 请求
        response: HTTP 响应
        repository: 会话仓储

    Returns:
        会话信息

    Raises:
        HTTPException: 参数不合法
    """
    if not payload.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_user_id", "message": "缺少用户 ID"},
        )

    #  ** 建本站的会话 **——
    #   ** ⚠️ 明文 token 只在这一刻出现 **。
    _record, token = await create_site_session(
        repository,
        payload.user_id,
        user_agent=request.headers.get("user-agent", ""),
    )

    #  ** 下发 cookie **——
    #   ** HttpOnly + SameSite=Lax + Path=/，** 不设 domain **。
    cookie = build_session_cookie(
        token,
        secure=os.environ.get("NODE_ENV") == "production",
    )
    response.headers.append("Set-Cookie", format_set_cookie(cookie))

    return SessionResponse(
        user_id=payload.user_id,
        display_name=payload.display_name,
        email=payload.email,
        roles=payload.roles,
    )


@router.get("/me", response_model=SessionResponse)
async def me_endpoint(
    request: Request,
    repository: Annotated[Any, Depends(get_session_repository)],
) -> SessionResponse:
    """读当前登录用户。

    ⚠️ **没登录返回 401** —— 不返回 null，
    ** 让前端能明确区分「没登录」和「出错了」**。

    Args:
        request: HTTP 请求
        repository: 会话仓储

    Returns:
        会话信息

    Raises:
        HTTPException: 没登录
    """
    token = request.cookies.get(SESSION_COOKIE_NAME)
    record = await resolve_site_session(repository, token)

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    return SessionResponse(
        user_id=record.user_id,
        display_name="",
        email="",
        roles=[],
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout_endpoint(
    request: Request,
    response: Response,
    repository: Annotated[Any, Depends(get_session_repository)],
) -> None:
    """退出登录 —— **只退本站**。

    ⚠️ **其他站的会话还在** —— 「退出所有设备」是另一回事，
    ** 那个靠事件传播 **。

    Args:
        request: HTTP 请求
        response: HTTP 响应
        repository: 会话仓储
    """
    token = request.cookies.get(SESSION_COOKIE_NAME)
    record = await resolve_site_session(repository, token)

    if record is not None:
        await repository.delete(record.session_id)

    #  ** 清 cookie **——** 路径和名字必须跟建的时候一样 **。
    response.headers.append(
        "Set-Cookie",
        format_set_cookie(
            build_session_cookie(
                "",
                max_age=0,
                secure=os.environ.get("NODE_ENV") == "production",
            )
        ),
    )


@router.post("/revoke", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_endpoint(
    payload: RevokePayload,
    request: Request,
    repository: Annotated[Any, Depends(get_session_repository)],
) -> None:
    """接收「退出所有设备」通知 —— **作废该用户的本地会话**。

    ⚠️ **这是 identity 通知各站的回调地址 **——
    ** ** 用户点「退出所有设备」时，** identity 会 POST 到这儿 **。

    ⚠️ **⚠️ 必须验签名 **——
    ** ** 不验的话，** 任何人都能让你作废别人的会话 **。

    Args:
        payload: 退出通知
        request: HTTP 请求
        repository: 会话仓储

    Raises:
        HTTPException: 签名不对
    """
    expected = os.environ.get("SITE_LOGOUT_SECRET", "")
    if expected:
        signature = request.headers.get("x-scholar-signature", "")
        payload_body = json.dumps(
            payload.model_dump(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        expected_signature = hmac.new(
            expected.encode("utf-8"),
            payload_body.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_signature, signature):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "invalid_signature", "message": "签名不对"},
            )

    if payload.user_id:
        await repository.delete_all_for_user(payload.user_id)
