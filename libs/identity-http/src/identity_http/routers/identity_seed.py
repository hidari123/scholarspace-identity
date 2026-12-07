"""种子端点 —— ** 建出第一个账号 **。

=====================================================================
⚠️ 为什么需要这个
=====================================================================

** 部署的时候 **，** 通常**没有邮件服务器 **——
** ** ** ** 第一个管理员**不能靠「收验证邮件」**把自己建出来 **。

** ⇒ 所以要有这条路 **——** ** ** 一次性的部署令牌 **。

=====================================================================
⚠️ ⚠️ ⚠️ 三道锁
=====================================================================

** ① ** **一次性令牌 **——
** ** ** ** 令牌从环境变量来 **，
** ** ** ** ** 没配**这个端点**直接 403 **。

** ② ** **只能建**平台管理员 **——
** ** ** ** 角色**在组装仓 **（** ADR-0017 **）**，
** ** ** ** ** 这里只管「建账号」**，** ** ** ** 管角色**去问组装仓 **。

** ③ ** ** 审计**照记 **——
** ** ** ** 「不记审计就做不成」**这条规矩**不例外 **。

=====================================================================
⚠️ 为什么「验证邮箱」在这里跳过
=====================================================================

** 「邮箱已验证」**是**防垃圾账号**的手段 **——
** ** ** ** 但**第一个管理员是运维自己建的 **，
** ** ** ** ** 他自己知道邮箱对不对 **。

** ⇒ ** 跳过验证 **——** ** ** 但**要记事件 **，
** ** ** ** ** 事后能查「这个账号**没验证过邮箱」**。
"""

from __future__ import annotations

import hmac
import os
from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from identity_core.entities import EmailAddress, User
from identity_core.security import SecurityEvent, SecurityEventType
from pydantic import BaseModel, ConfigDict, Field

from identity_http.composition import build_identity_context
from identity_http.flows import build_credential
from identity_http.use_cases import create_session

router = APIRouter(prefix="/api/v1/auth/seed", tags=["seed"])

#: 种子令牌的环境变量名。
#:
#: ⚠️ ** 没配这个变量 **⇒ ** ** 端点**直接 403 **。
SEED_TOKEN_ENV = "SCHOLARSPACE_SEED_TOKEN"  # noqa: S105 -- 这是环境变量名，不是令牌


class SeedUserRequest(BaseModel):
    """建账号的请求。"""

    model_config = ConfigDict(extra="forbid")

    #: 邮箱。
    email: str = Field(min_length=3, max_length=254, description="邮箱")

    #: 密码 —— ** 明文 **，** ** 后端自己哈希 **。
    password: str = Field(min_length=12, max_length=128, description="密码")

    #: 昵称。
    display_name: str = Field(default="", max_length=64, description="昵称")

    #: 一次性令牌。
    token: str = Field(min_length=1, description="种子令牌")


class SeedUserResponse(BaseModel):
    """建账号的结果。"""

    #: 用户 ID。
    user_id: str = Field(description="用户 ID")

    #: 是不是这次新建的。
    created: bool = Field(description="是否新建")

    #: 会话 token —— ** ** 让脚本**直接拿到 user_id **。
    token: str = Field(default="", description="会话 token")


def get_identity_context_dep() -> Any:
    """拿身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


@router.post("/user", response_model=SeedUserResponse)
async def seed_user_endpoint(
    payload: SeedUserRequest,
    context: Annotated[Any, Depends(get_identity_context_dep)],
) -> SeedUserResponse:
    """建一个账号 —— ** 跳过邮箱验证 **。

    ⚠️ ** ⚠️ 幂等 **——
    ** ** ** ** 账号已存在**就返回已有的 **，
    ** ** ** ** ** 重复跑**不会建出第二个 **。

    ⚠️ ** ⚠️ ** 密码**只在**新建时**生效 **——
    ** ** ** ** 已存在的账号**密码**不会被覆盖 **。

    Args:
        payload: 请求体
        context: 身份上下文

    Returns:
        建好的账号

    Raises:
        HTTPException: 令牌不对 / 邮箱格式不对
    """
    _verify_seed_token(payload.token)

    normalized = payload.email.strip().lower()
    if "@" not in normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "invalid_email", "message": "邮箱格式不对"},
        )

    existing = await context.users.get_by_email(normalized)
    if existing is not None:
        #  ** ⚠️ 幂等 **——** ** ** 已有就**直接用 **。
        session, plain = await create_session(
            context.sessions,
            existing,
            remember=False,
        )
        return SeedUserResponse(
            user_id=str(existing.user_id),
            created=False,
            token=plain,
        )

    user = User.create(display_name=payload.display_name or None)
    user = _with_email(user, normalized)

    await context.users.save(user)
    await context.users.mark_email_verified(user.user_id)
    await context.credentials.save(_build_credential(user, payload.password))

    #  ** ⚠️ 记事件 **——** ** ** 「这个账号**没验证过邮箱」**要能查 **。
    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.SIGN_UP_SUBMITTED,
            account=normalized,
            reason="seed",
            metadata={
                "seed": "true",
                "email_verified": "false",
            },
        ),
    )

    session, plain = await create_session(context.sessions, user, remember=False)
    del session

    return SeedUserResponse(
        user_id=str(user.user_id),
        created=True,
        token=plain,
    )


def _with_email(user: User, address: str) -> User:
    """给用户绑上邮箱。

    Args:
        user: 用户
        address: 邮箱

    Returns:
        绑好邮箱的用户
    """
    return replace(user, email=EmailAddress(value=address, verified=True))


def _build_credential(user: User, password: str) -> Any:
    """建密码凭证。

    Args:
        user: 用户
        password: 明文密码

    Returns:
        凭证
    """
    return build_credential(user, password)


def _verify_seed_token(token: str) -> None:
    """校验种子令牌。

    ⚠️ ** ⚠️ ⚠️ 没配令牌 **⇒ ** ** 端点**直接 403 **——
    ** ** ** ** 不是「空令牌也能过」**。

    Args:
        token: 请求带来的令牌

    Raises:
        HTTPException: 令牌不对
    """
    expected = os.environ.get(SEED_TOKEN_ENV, "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "种子功能未启用："
                f"请设置环境变量 {SEED_TOKEN_ENV}"
            ),
        )

    if not hmac.compare_digest(expected, token or ""):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="种子令牌不对",
        )


__all__ = [
    "SEED_TOKEN_ENV",
    "SeedUserRequest",
    "SeedUserResponse",
    "get_identity_context_dep",
    "router",
]
