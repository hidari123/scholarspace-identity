"""验证类 Stage —— ** 邮箱验证 / 二次验证 **。

=====================================================================
为什么要有这些 Stage
=====================================================================

** authentik 的模型 **：
> 「Enrollment flow = Email stage + User Write stage **（** 验证通过才写用户 **）。」

** ⇒ 我们也这样做 **——
** ** 「消除账号枚举」要求「验证之前不给会话」**，
** ** 这正是「验证通过才写用户」的等价物 **。

=====================================================================
⚠️ 为什么验证 Stage 在 flows 层而不是 engine
=====================================================================

** `engine.py` 是**引擎原语**（** Flow / Stage / Policy **）——
** ** 它不知道「邮箱」是什么 **。

** ⇒ 具体 Stage 放在 `flows.py` / `stages.py` **——
** ** 引擎保持零业务 **。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from identity_core.entities import User

from identity_flows.engine import StageContext, StageResult

__all__ = [
    "CreateUserStage",
    "EmailVerificationStage",
    "RequireVerifiedEmailStage",
    "TotpVerificationStage",
]


@dataclass(frozen=True, slots=True)
class EmailVerificationStage:
    """发验证邮件 —— ** 流程在这里挂起 **。

    ⚠️ ** 为什么「发信」是一个 Stage **——
       ** 因为它是流程的一步 **：
       ** ** 收集邮箱 → 发信 → 用户点链接 → 回来继续 **。

    ⚠️ ** 怎么发信 **——
       ** ** 领域层不知道 SMTP 的存在 **，
       ** ** 所以这里只**产出意图**，** 由 application 层执行 **。

    ⚠️ ** 挂起后 `FlowStatus.PENDING` **——
       ** ** 调用方要记住流程状态 **（** session / redis **），
       ** ** 用户点链接回来时 `continue_flow` 接着跑 **。
    """

    stage_id: ClassVar[str] = "send_email_verification"
    allows_anonymous: ClassVar[bool] = True

    def run(self, context: StageContext) -> StageResult:
        """执行 —— ** 产出「要发信」这个意图 **。"""
        #  ** ⚠️ 邮箱要从 `user.email` 上读 **——
        #   ** ** `BindEmailStage` 会把 `pending_email` 清掉 **，
        #   ** ** 它已经写进 `user.email` 了 **。
        email = (
            context.user.email.value
            if context.user is not None and context.user.email is not None
            else (context.pending_email or "")
        )
        if not email:
            return StageResult(
                ok=False,
                pending_reason="common.identity.error.email_required",
            )

        #  ** 记录「要发信」——** application 层会读这个 **。
        context.set("pending_verification_email", email)
        return StageResult(
            ok=False,
            pending_reason="common.identity.error.check_email",
        )


@dataclass(frozen=True, slots=True)
class RequireVerifiedEmailStage:
    """要求邮箱已验证 —— ** 验证通过后才跑这个 **。

    ⚠️ ** 为什么单独一个 Stage **——
       ** 因为「验证」和「要验证」是两件事 **：
       ** - `EmailVerificationStage` —— ** 发信 **（** 第一次跑 **）；
       ** - ** 这个 —— ** 检查是不是验证过了 **（** 用户回来时跑 **）。

    ⚠️ ** 没验证就挂起 **——
       ** ** 不是失败 **，** 是「还没完」**。
    """

    stage_id: ClassVar[str] = "require_verified_email"
    allows_anonymous: ClassVar[bool] = True

    def run(self, context: StageContext) -> StageResult:
        """执行。"""
        user = context.user
        if user is None:
            return StageResult(
                ok=False,
                error="common.identity.error.user_required",
            )

        if user.email is None or not user.email.verified:
            return StageResult(
                ok=False,
                pending_reason="common.identity.error.email_not_verified",
            )

        return StageResult(ok=True)


@dataclass(frozen=True, slots=True)
class TotpVerificationStage:
    """TOTP 二次验证 —— ** MFA 的一种 **。

    ⚠️ ** 为什么放在 flows 层 **——
       ** ** TOTP 的算法细节在 `identity-providers` **，
       ** ** 这里只管流程上的位置 **。

    ⚠️ ** 校验在 application 层做 **——
       ** ** 领域层不碰密钥 **。
    """

    stage_id: ClassVar[str] = "totp_verification"
    allows_anonymous: ClassVar[bool] = True

    def run(self, context: StageContext) -> StageResult:
        """执行。"""
        code = context.get("totp_code")
        if not code:
            return StageResult(
                ok=False,
                pending_reason="common.identity.error.totp_required",
            )

        #  ** application 层会校验并写 `totp_verified` **。
        if not context.get("totp_verified"):
            return StageResult(
                ok=False,
                error="common.identity.error.invalid_totp",
            )

        context.set("totp_verified", True)
        return StageResult(ok=True)


@dataclass(frozen=True, slots=True)
class CreateUserStage:
    """创建用户。

    ⚠️ ** 若上游已建用户（如 `BindEmailStage`），则复用 **。
    """

    stage_id: ClassVar[str] = "create_user"
    allows_anonymous: ClassVar[bool] = True

    def run(self, context: StageContext) -> StageResult:
        """执行。"""
        if context.user is None:
            context.user = User.create()
        return StageResult(ok=True)
