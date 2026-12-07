"""用户的只读查询 —— ** 给组装仓问「这人存在吗」**。

=====================================================================
⚠️ 为什么要有这个
=====================================================================

** ADR-0017 的分工 **：
- ** `identity`（独立仓）** = **「你是谁」** —— ** 用户表在这 **；
- ** `auth`（组装仓）** = **「你能做什么」**。

** ⇒ ** auth 侧要判断「目标用户存在吗」**，
** ** ** ** 就得**问 identity **。

=====================================================================
⚠️ ⚠️ ⚠️ 这个端点为什么不需要登录
=====================================================================

** 它**只回「有没有这个人」**——
** ** ** ** ** 不回**邮箱、昵称、角色 **。

** ⇒ ** ** 跨仓调用**是**服务端对服务端 **，
** ** ** ** ** 用网关签名**鉴权 **（** 不走 cookie **）。

** ⚠️ ** 为什么「有没有这个人」**可以公开 **——
** ** ** ** ** 这跟「账号枚举」**是两回事 **：
** ** ** ** 账号枚举是**「这个邮箱注册过吗」**（** 能用来撞库 **）；
** ** ** ** ** 「这个 user_id 存在吗」**要**先知道 user_id **，
** ** ** ** ** ** 而 user_id **不是猜得出来的 **。
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from identity_http.composition import build_identity_context

router = APIRouter(prefix="/api/v1/auth/users", tags=["users"])


def get_identity_context_dep() -> Any:
    """拿身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


@router.get("/{user_id}")
async def get_user_endpoint(
    user_id: UUID,
    context: Annotated[Any, Depends(get_identity_context_dep)],
) -> dict[str, object]:
    """查一个用户 —— ** 只回「在不在」和「是不是活跃」**。

    ⚠️ ** ⚠️ ** 不回邮箱、昵称 **——
    ** ** ** ** ** 「你要问我是谁」**那是**别的端点的事 **，
    ** ** ** ** ** 这个端点**只回答「这个 user_id 认不认识」**。

    Args:
        user_id: 用户 ID
        context: 身份上下文

    Returns:
        用户的存在状态

    Raises:
        HTTPException: 用户不存在
    """
    user = await context.users.get(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "user_not_found", "message": "用户不存在"},
        )

    return {
        "user_id": str(user.user_id),
        "is_active": user.is_active,
    }


__all__ = ["get_identity_context_dep", "router"]
