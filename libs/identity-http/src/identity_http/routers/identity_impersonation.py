"""管理员冒充的 HTTP 层。

=====================================================================
⚠️ ⚠️ ⚠️ 为什么这个接口要单独一个 router
=====================================================================

** 冒充**是**最危险的功能之一 **——
** ** ** 「管理员能变成任何人」**。

** ⇒ ** 权限检查**、**理由校验**、**事件记录**、
** ** ** ** 三件事**必须在同一层** **，
** ** ** ** 散开了**迟早会漏掉一个** **。

=====================================================================
⚠️ 权限从哪来
=====================================================================

** 角色**在组装仓**（** ADR-0017 **）**——
** ⇒ ** 这里用网关签名去问 **。

** ⇒ ** 拿不到角色 **⇒ ** ** 当没有角色 **⇒ ** ** 拒绝 **。
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from identity_core.impersonation import (
    ImpersonationError,
    ImpersonationRequest,
)
from pydantic import BaseModel, ConfigDict, Field

from identity_http.access import build_role_provider
from identity_http.composition import build_identity_context
from identity_http.impersonation import (
    ImpersonationContext,
    end_impersonation,
    start_impersonation,
)
from identity_http.storage.impersonation_memory import InMemoryImpersonationRepository
from identity_http.use_cases import hash_token

router = APIRouter(prefix="/api/v1/auth/impersonation", tags=["impersonation"])

#: 会话 cookie 名。
SESSION_COOKIE = "scholarspace_session"

#: 能冒充的角色。
IMPERSONATOR_ROLES = frozenset({"platform_admin", "tenant_admin"})


class ImpersonationStartRequest(BaseModel):
    """开始冒充的请求。"""

    model_config = ConfigDict(extra="forbid")

    #: 要冒充的用户 ID。
    target_id: str = Field(min_length=1, max_length=64, description="目标用户 ID")

    #: 理由 —— ** ** 必填 **，** ** 事后审计要看 **。
    reason: str = Field(min_length=1, max_length=500, description="理由")

    #: 持续时间（秒）。
    duration_seconds: int = Field(default=3600, ge=1, le=3600, description="持续时间（秒）")


class ImpersonationResponse(BaseModel):
    """冒充的结果。"""

    #: 冒充会话 ID。
    session_id: str = Field(description="冒充会话 ID")

    #: 目标用户 ID。
    target_id: str = Field(description="目标用户 ID")

    #: 目标用户的会话 token —— ** ** 浏览器拿去用 **。
    token: str = Field(description="目标用户的会话 token")

    #: 什么时候到期。
    expires_at: str = Field(description="到期时间")


def get_impersonation_context() -> ImpersonationContext:
    """拿到冒充用例上下文。

    Returns:
        冒充上下文
    """
    identity = build_identity_context()
    return ImpersonationContext(
        impersonations=InMemoryImpersonationRepository(),
        sessions=identity.sessions,
        events=identity.events,
        users=identity.users,
    )


async def _require_impersonator(request: Request) -> str:
    """确认这个人有冒充的权限。

    ⚠️ ** ⚠️ ⚠️ 三道检查 **——
    ** ** ** ① 登录了吗 **；
    ** ** ** ② 角色对吗 **；
    ** ** ** ③ 理由有吗 **（** ③ 在用例层 **）。

    Args:
        request: HTTP 请求

    Returns:
        管理员的 user_id

    Raises:
        HTTPException: 没登录 / 角色不够
    """
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "未登录"},
        )

    identity = build_identity_context()
    session = await identity.sessions.get_by_token_hash(hash_token(token))
    if session is None or session.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "登录已失效"},
        )

    #  ** ⚠️ 角色在组装仓 **——** ** 这里去问它 **。
    #   ** ** ** 拿不到 **⇒ ** ** 当没有角色 **⇒ ** ** 拒绝 **。
    roles = await build_role_provider().roles_of(str(session.user_id))
    if not roles & IMPERSONATOR_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "insufficient_role", "message": "没有冒充的权限"},
        )

    return str(session.user_id)


@router.post("", response_model=ImpersonationResponse)
async def start_impersonation_endpoint(
    payload: ImpersonationStartRequest,
    request: Request,
    actor_id: Annotated[str, Depends(_require_impersonator)],
    context: Annotated[Any, Depends(get_impersonation_context)],
) -> ImpersonationResponse:
    """开始冒充。

    ⚠️ ** ⚠️ ⚠️ 理由必填 **——
    ** ** ** 「我只是想看看」**不算理由 **。

    Args:
        payload: 请求体
        request: HTTP 请求
        actor_id: 管理员 user_id
        context: 冒充上下文

    Returns:
        冒充结果

    Raises:
        HTTPException: 理由不合格 / 目标不存在 / 已有冒充在进行
    """
    try:
        result = await start_impersonation(
            context,
            ImpersonationRequest(
                actor_id=actor_id,
                target_id=payload.target_id,
                reason=payload.reason,
                duration_seconds=payload.duration_seconds,
            ),
            ip=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
        )
    except ImpersonationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": error.message},
        ) from error

    return ImpersonationResponse(
        session_id=result.session.session_id,
        target_id=result.session.target_id,
        token=result.target_token,
        expires_at=result.session.expires_at.isoformat(),
    )


@router.delete("/{session_id}")
async def end_impersonation_endpoint(
    session_id: str,
    request: Request,
    actor_id: Annotated[str, Depends(_require_impersonator)],
    context: Annotated[Any, Depends(get_impersonation_context)],
) -> dict[str, str]:
    """结束冒充。

    ⚠️ ** 「结束」也要记事件 **——
    ** ** ** 配合 `started_at` **，** ** ** 事后能算出待了多久 **。

    Args:
        session_id: 冒充会话 ID
        request: HTTP 请求
        actor_id: 管理员 user_id
        context: 冒充上下文

    Returns:
        结束结果

    Raises:
        HTTPException: 会话不存在 / 不属于这个管理员
    """
    session = await context.impersonations.get(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "impersonation_not_found", "message": "冒充会话不存在"},
        )
    if session.actor_id != actor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "impersonation_not_owned", "message": "这不是你的冒充会话"},
        )

    try:
        ended = await end_impersonation(
            context,
            session_id,
            ip=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
        )
    except ImpersonationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": error.message},
        ) from error

    return {
        "session_id": ended.session_id,
        "state": ended.state.value,
        "ended_at": ended.ended_at.isoformat() if ended.ended_at else "",
    }
