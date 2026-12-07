"""退出传播路由 —— **「退出所有设备」的跨站机制**。

=====================================================================
三个端点
=====================================================================

| 端点 | 谁调 | 干什么 |
|---|---|---|
| `POST /api/v1/auth/session/subscribers` | ** 各站自己登记 ** | 登记回调地址 |
| `DELETE /api/v1/auth/session/subscribers/{client_id}` | ** 各站自己注销 ** | 注销回调地址 |
| `POST /api/v1/auth/session/sign-out-all` | ** 用户点「退出所有设备」** | 撤销会话 + 通知各站 |

=====================================================================
⚠️ 为什么登记是「各站自己登记」
=====================================================================

** ⇒ identity 不用知道有哪些站 **——
** ** 各站启动时把自己的回调地址报上来 **。

** ⇒ 加一个新站不用改 identity **——
** ** 新站自己来登记 **。

** ⇒ 这跟「identity 永远不需要知道下游的存在」一致 **——
** ** 见 ADR-0017 的决策 3 **。
"""

from __future__ import annotations

from functools import cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from identity_core.logout_propagation import (
    LogoutEvent,
    SubscriberRegistry,
)
from pydantic import BaseModel, ConfigDict, Field

from identity_http.composition import build_identity_context
from identity_http.logout_propagation import (
    LogoutPropagationError,
    LogoutPropagationResult,
    propagate_logout,
    register_logout_subscriber,
)
from identity_http.use_cases import _hash_token, sign_out_all

__all__ = ["get_subscriber_registry", "router"]

router = APIRouter(prefix="/api/v1/auth/session", tags=["logout-propagation"])


class _StrictModel(BaseModel):
    """严格模式的基类。"""

    model_config = ConfigDict(extra="forbid")


class SubscriberPayload(_StrictModel):
    """登记订阅者的请求体。"""

    client_id: str = Field(description="站的 client id")
    callback_url: str = Field(description="回调地址（** identity POST 到这儿 **）")
    secret: str = Field(default="", description="回调用的密钥（** identity 签名用 **）")
    display_name: str = Field(default="", description="站的名字")


class SubscriberResponse(_StrictModel):
    """订阅者信息。"""

    client_id: str = Field(description="站的 client id")
    callback_url: str = Field(description="回调地址")
    display_name: str = Field(default="", description="站的名字")


class SignOutAllResponse(_StrictModel):
    """「退出所有设备」的结果。"""

    revoked: int = Field(description="撤销了几个 identity 会话")
    notified: int = Field(description="通知成功几个站")
    failed: int = Field(default=0, description="通知失败几个站")
    failures: list[str] = Field(default_factory=list, description="失败的站（** client_id:原因 **）")


def get_identity_context() -> Any:
    """拿到身份用例上下文（** 查 identity 自己的会话 **）。

    Returns:
        身份上下文
    """
    return build_identity_context()


@cache
def get_subscriber_registry() -> SubscriberRegistry:
    """拿到订阅者登记表。

    ⚠️ **用模块级单例** —— 内存实现有状态，
    每次请求新建一个的话，**登记了就找不到**。

    ⚠️ **生产环境从数据库读** —— 或者从环境变量读。

    Returns:
        登记表
    """
    return SubscriberRegistry()


def _to_http_error(error: LogoutPropagationError) -> HTTPException:
    """把用例错误变成 HTTP 错误。

    Args:
        error: 用例错误

    Returns:
        HTTP 异常
    """
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": error.code, "message": error.message},
    )


@router.post("/subscribers", response_model=SubscriberResponse)
async def register_subscriber_endpoint(
    payload: SubscriberPayload,
    registry: Annotated[Any, Depends(get_subscriber_registry)],
) -> SubscriberResponse:
    """登记订阅者 —— ** 各站启动时调这个 **。

    ⚠️ **⚠️ 这个端点必须受限 **——
    ** ** 任何人都能登记回调地址的话，
    ** ** identity 就会往任意地址发 POST **（** SSRF **）**。
    ** ** 生产环境要加管理端鉴权 **。

    Args:
        payload: 订阅信息
        registry: 登记表

    Returns:
        订阅者信息

    Raises:
        HTTPException: 参数不合法
    """
    try:
        subscriber = register_logout_subscriber(
            registry,
            payload.client_id,
            payload.callback_url,
            payload.secret,
            payload.display_name,
        )
    except LogoutPropagationError as error:
        raise _to_http_error(error) from error

    return SubscriberResponse(
        client_id=subscriber.client_id,
        callback_url=subscriber.callback_url,
        display_name=subscriber.display_name,
    )


@router.delete("/subscribers/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unregister_subscriber_endpoint(
    client_id: str,
    registry: Annotated[Any, Depends(get_subscriber_registry)],
) -> None:
    """注销订阅者。

    Args:
        client_id: 站的 client id
        registry: 登记表
    """
    registry.unregister(client_id)


@router.post("/sign-out-all", response_model=SignOutAllResponse)
async def sign_out_all_endpoint(
    request: Request,
    response: Response,
    registry: Annotated[Any, Depends(get_subscriber_registry)],
    context: Annotated[Any, Depends(get_identity_context)],
) -> SignOutAllResponse:
    """退出所有设备 —— ** 撤销 identity 的会话 + 通知各站 **。

    ⚠️ **⚠️ 必须带 identity 自己的会话 cookie**——
    ** ** 不带就 401 **。
    ** ** 免得别人能让你「退出所有设备」**。

    Args:
        request: 请求对象
        response: 响应对象
        registry: 登记表
        context: 身份上下文

    Returns:
        传播结果

    Raises:
        HTTPException: 没登录
    """
    #  ** ⚠️ 先鉴权 **——
    #   ** 「退出所有设备」是个敏感操作 **。
    token = request.cookies.get("scholarspace_session")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    session = await context.sessions.get_by_token_hash(_hash_token(token))
    if session is None or session.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    user_id = session.user_id

    #  ** 撤销 identity 自己的全部会话 **。
    revoked = await sign_out_all(context, user_id)

    #  ** 通知各站撤本地会话 **。
    result: LogoutPropagationResult = await propagate_logout(
        registry,
        LogoutEvent(user_id=user_id, scope="all"),
    )

    #  ** 本站的 cookie 也要清掉 **。
    response.delete_cookie("scholarspace_session", path="/")

    return SignOutAllResponse(
        revoked=revoked,
        notified=result.notified,
        failed=result.failed,
        failures=[f"{client_id}:{reason}" for client_id, reason in result.failures],
    )
