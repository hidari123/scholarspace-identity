"""流程引擎的适配层 —— ** 把 `identity-flows` 接到 HTTP 层 **。

=====================================================================
为什么要这一层
=====================================================================

** `identity-flows` 是**纯领域**的 **——
** ** 它不知道「用户存在哪」**、**「密码怎么哈希」**、**「邮件怎么发」**。

** `identity-http` 知道这些 **——
** ** 它有 repository、有 hasher、有 email sender **。

** ⇒ 这一层负责「翻译」**——
** ** 流程的 `StageContext` ↔ 领域里的 `User` **。

=====================================================================
⚠️ 流程与用例的分工
=====================================================================

| 谁 | 干什么 |
|---|---|
| ** `identity-flows` ** | ** ** 编排 **（** 哪个 stage、什么顺序、策略怎么评估 **）** |
| ** `identity-http` ** | ** ** 执行 **（** 落库、哈希、发信 **）** |

** ⇒ HTTP 层的 `sign_up` **从「自己一步步做」改成「跑流程」**。
"""

from __future__ import annotations

from typing import Any

from identity_core.entities import Credential, CredentialType, EmailAddress, User
from identity_flows import (
    Flow,
    FlowStatus,
    StageContext,
    continue_flow,
    get_email_verified_signup_flow,
)
from identity_providers import BcryptHasher

__all__ = [
    "FlowOutcome",
    "resume_signup_flow",
    "run_signup_flow",
]


class FlowOutcome:
    """一次流程执行的结果。

    ⚠️ ** 为什么要自己包一层 **——
       ** `FlowResult` 是领域对象 **，
       ** ** 这里要加「要不要发信」「要不要建会话」这些应用层的东西 **。
    """

    def __init__(
        self,
        *,
        status: FlowStatus,
        user: User | None = None,
        error: str | None = None,
        pending_email: str | None = None,
    ) -> None:
        """初始化。

        Args:
            status: 流程状态
            user: 产出的用户（** 还没落库 **）
            error: 错误码
            pending_email: 要发验证信的邮箱
        """
        self.status = status
        self.user = user
        self.error = error
        self.pending_email = pending_email

    @property
    def completed(self) -> bool:
        """是否跑完了。"""
        return self.status is FlowStatus.COMPLETED

    @property
    def pending(self) -> bool:
        """是否挂起（** 等用户去验证 **）。"""
        return self.status is FlowStatus.PENDING


async def run_signup_flow(
    *,
    address: str,
    password: str,
    display_name: str = "",
) -> FlowOutcome:
    """跑注册流程（** 邮箱验证版 **）。

    ⚠️ ** 为什么是「邮箱验证版」**——
       ** ** 这是「消除账号枚举」的机制 **：
       ** ** 流程跑到「发验证信」就挂起 **，
       ** ** 用户点链接回来才继续 **。

    Args:
        address: 邮箱
        password: 原始密码
        display_name: 昵称

    Returns:
        流程结果
    """
    flow = get_email_verified_signup_flow()
    stage_context = StageContext(
        data={
            "email": address,
            "password": password,
            "display_name": display_name,
        },
    )

    result = await _execute(flow, stage_context)

    return FlowOutcome(
        status=result.status,
        user=result.user,
        error=result.error,
        pending_email=_str_or_none(stage_context.get("pending_verification_email")),
    )


async def resume_signup_flow(
    *,
    user: User,
    address: str,
) -> FlowOutcome:
    """继续注册流程（** 用户点验证链接回来了 **）。

    ⚠️ ** 必须带 `resume_from`**——
       ** ** 不然 `EmailVerificationStage` 会再跑一次 **，
       ** ** 又挂起 **，** 永远完不成 **。

    Args:
        user: 已落库的用户
        address: 邮箱

    Returns:
        流程结果
    """
    flow = get_email_verified_signup_flow()
    stage_context = StageContext(user=user, data={"email": address})

    result = await _execute(
        flow,
        stage_context,
        resume_from="send_email_verification",
    )

    return FlowOutcome(
        status=result.status,
        user=result.user,
        error=result.error,
    )


async def _execute(
    flow: Flow,
    stage_context: StageContext,
    *,
    resume_from: str | None = None,
) -> Any:
    """执行流程。

    ⚠️ ** `continue_flow` 是同步的 **——
       ** ** 但流程里可能有异步动作（** 发信 **）**，
       ** ** 所以这里留个口子 **——
       ** ** 将来要做异步 stage 时改这里就行 **。

    Args:
        flow: 流程
        stage_context: 上下文
        resume_from: 从哪一步之后接着跑

    Returns:
        流程结果
    """
    return continue_flow(flow, stage_context, resume_from=resume_from)


def build_verified_user(address: str, display_name: str = "") -> User:
    """建一个「待验证」的用户。

    ⚠️ ** 邮箱**没**验证 **——
       ** ** 验证通过才 `mark_verified` **。

    Args:
        address: 邮箱
        display_name: 昵称

    Returns:
        用户
    """
    return User.create(
        email=EmailAddress(value=address),
        display_name=display_name.strip() or None,
    )


def build_credential(user: User, password: str) -> Credential:
    """建密码凭据。

    ⚠️ ** 哈希用 `BcryptHasher` **——
       ** ** 必须跟登录校验用的是同一个 **——
       ** ** 不然「存的是 scrypt、验的是 bcrypt」**，
       ** ** ** 密码**永远**验不过 **。

       ** ⚠️ `identity_core.credentials` 里那个 scrypt 版本 **——
       ** ** ** **不是**登录用的那个 **——
       ** ** ** 两套并存容易搞混 **。

    Args:
        user: 用户
        password: ** 原始密码 **（** 这里哈希 **）

    Returns:
        凭据
    """
    return Credential(
        user_id=user.user_id,
        credential_type=CredentialType.PASSWORD,
        secret_hash=BcryptHasher().hash(password),
    )


def _str_or_none(value: Any) -> str | None:
    """把任意值转成字符串或 `None`。

    Args:
        value: 值

    Returns:
        字符串或 `None`
    """
    if value is None:
        return None
    return str(value)
