"""注册模式的用例 —— ** 「这次注册让不让过」**。

=====================================================================
⚠️ 为什么要有这一层
=====================================================================

** 「谁能注册」**是**部署形态的一部分 **——
** ** ** ** 开发时**随便注册 **，
** ** ** ** 线上**要邀请码 **，
** ** ** ** 内部工具**一个人都不许注册 **。

** ⇒ ** 收进一个 `RegistrationPolicy` **——
** ** ** ** 判断**只写一遍 **，
** ** ** ** 各处**（** 注册、** 前端显示 **）**问同一个 **。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from identity_core.invitation import (
    Invitation,
    InvitationError,
    hash_invite_code,
)
from identity_core.registration import (
    RegistrationMode,
    RegistrationPolicy,
    registration_mode_from_env,
)

__all__ = [
    "InvitationRepository",
    "RegistrationContext",
    "RegistrationDecision",
    "RegistrationMode",
    "RegistrationPolicy",
    "build_registration_policy",
    "check_registration",
    "redeem_invitation",
]


@runtime_checkable
class InvitationRepository(Protocol):
    """邀请仓储。"""

    async def get_by_hash(self, code_hash: str) -> Invitation | None:
        """按哈希取一个邀请。

        Args:
            code_hash: 邀请码的哈希

        Returns:
            邀请；不存在返回 `None`
        """
        ...

    async def save(self, invitation: Invitation) -> None:
        """存一个邀请。

        Args:
            invitation: 邀请
        """
        ...

    async def create(self, invitation: Invitation) -> Invitation:
        """建一个邀请。

        Args:
            invitation: 邀请

        Returns:
            建好的邀请
        """
        ...


@dataclass(frozen=True, slots=True)
class RegistrationContext:
    """注册用例上下文。"""

    #: 注册策略。
    policy: RegistrationPolicy

    #: 邀请仓储。
    invitations: InvitationRepository


@dataclass(frozen=True, slots=True)
class RegistrationDecision:
    """一次注册判断的结论。"""

    #: 让不让注册。
    allowed: bool

    #: 错误码（** 不让的时候有 **）。
    code: str = ""

    #: 错误说明。
    message: str = ""

    #: 状态码。
    status_code: int = 200


def build_registration_policy(raw: str | None = None) -> RegistrationPolicy:
    """组装注册策略。

    ⚠️ ** 环境变量名跟前端**同名 **——
    ** ** ** ** `REGISTRATION_MODE` **。

    Args:
        raw: 环境变量的值（** 不给就从环境读 **）

    Returns:
        注册策略
    """
    value = raw if raw is not None else os.environ.get("REGISTRATION_MODE")
    return RegistrationPolicy(registration_mode_from_env(value))


async def check_registration(
    context: RegistrationContext,
    *,
    invite_code: str = "",
) -> RegistrationDecision:
    """判断这次注册让不让过。

    ⚠️ ** ⚠️ 顺序很重要 **——
    ** ** ** ** 「完全关闭」**优先于**「邀请码对不对」**。

    Args:
        context: 注册上下文
        invite_code: 用户填的邀请码

    Returns:
        结论
    """
    if not context.policy.allows():
        return RegistrationDecision(
            allowed=False,
            code="registration_closed",
            message="当前不接受新用户注册",
            status_code=403,
        )

    if not context.policy.requires_invite_code():
        return RegistrationDecision(allowed=True)

    #  ** 要邀请码 **——
    #   ** ** ** 没填**直接拒 **——** ** ** 不用查库 **。
    if not invite_code.strip():
        return RegistrationDecision(
            allowed=False,
            code="invite_code_required",
            message="需要邀请码才能注册",
            status_code=400,
        )

    invitation = await context.invitations.get_by_hash(_hash(invite_code))
    if invitation is None:
        return RegistrationDecision(
            allowed=False,
            code="invite_code_invalid",
            message="邀请码无效",
            status_code=400,
        )

    try:
        invitation.redeem("")
    except InvitationError as error:
        return RegistrationDecision(
            allowed=False,
            code=error.code,
            message=error.message,
            status_code=error.status_code,
        )

    return RegistrationDecision(allowed=True)


async def redeem_invitation(
    context: RegistrationContext,
    *,
    invite_code: str,
    user_id: str,
) -> Invitation:
    """核销邀请码。

    ⚠️ ** ⚠️ 必须在「用户建好之后」调 **——
    ** ** ** ** 记下「**是谁**用掉的」**。

    Args:
        context: 注册上下文
        invite_code: 明文邀请码
        user_id: 用掉它的人

    Returns:
        核销后的邀请

    Raises:
        InvitationError: 邀请码无效 / 过期 / 用完
    """
    invitation = await context.invitations.get_by_hash(hash_invite_code(invite_code))
    if invitation is None:
        raise InvitationError("invite_code_invalid", "邀请码无效", 400)

    redeemed = invitation.redeem(user_id)
    await context.invitations.save(redeemed)
    return redeemed


def _hash(code: str) -> str:
    """算邀请码的哈希。

    Args:
        code: 明文邀请码

    Returns:
        哈希
    """
    return hash_invite_code(code)

