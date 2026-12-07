"""管理员冒充 —— ** Impersonation **。

=====================================================================
⚠️ 为什么要有这一层
=====================================================================

** 管理员排查问题的时候 **，
** ** ** 需要「以某个用户的身份」**看东西 **。

** ⇒ 这就是「冒充」**。

** ⚠️ ⚠️ ⚠️ 但这是**最危险的功能之一** **——
** ** ** 「管理员能变成任何人」**。

** ⇒ ** 三道锁 **：
- ** ① ** **必须给理由 **——** ** ** 理由进事件 **，** ** ** 事后能查 **；
- ** ② ** **开始和结束**都记事件 **——** ** ** 「进去了」**和**「出来了」**都要留痕 **；
- ** ③ ** **冒充会话**跟管理员会话**分开 **——** ** ** ** 结束冒充 **⇒ ** ** 管理员身份**立刻回来 **。

=====================================================================
⚠️ 为什么「理由」是必填的
=====================================================================

** 「我只是想看看」**不是理由 **。

** ⇒ ** 空白理由**拒绝 **，
** ⇒ ** 理由**原文进事件 **，
** ⇒ ** ** 事后审计能回答「他当时为什么进去」**。

=====================================================================
⚠️ authentik 的对照
=====================================================================

> 「Impersonation is enabled by default and requires a reason.
> Events are emitted when impersonation starts and ends.」

** ⇒ 本模块跟这个模型对齐 **。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum

__all__ = [
    "IMPERSONATION_MAX_DURATION_SECONDS",
    "ImpersonationError",
    "ImpersonationGrant",
    "ImpersonationRequest",
    "ImpersonationSession",
]


#: 冒充最长持续时间（秒）—— ** 默认 1 小时 **。
#:
#: ⚠️ ** 为什么要有上限 **——
#: ** ** 管理员「忘了自己在冒充」**是常态 **，
#: ** ** ** 一小时后**自动失效 **。
IMPERSONATION_MAX_DURATION_SECONDS = 3600

#: 理由的最短长度 —— ** 「随便写两个字」不算理由 **。
MIN_REASON_LENGTH = 5

#: 理由的最长长度 —— ** 太长的理由**塞不进事件 **。
MAX_REASON_LENGTH = 500


class ImpersonationError(Exception):
    """冒充的失败。

    ** 带 `code` **—— 接口层把它变成 HTTP 响应。
    """

    def __init__(self, code: str, message: str = "", status_code: int = 400) -> None:
        """记录错误码、说明和 HTTP 状态码。

        Args:
            code: 错误码
            message: 说明
            status_code: HTTP 状态码
        """
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.status_code = status_code


class ImpersonationState(StrEnum):
    """冒充的状态。"""

    #: 进行中。
    ACTIVE = "active"
    #: 已结束（** 正常退出 **）。
    ENDED = "ended"
    #: 已过期（** 到点自动失效 **）。
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class ImpersonationRequest:
    """一次冒充的申请。

    ⚠️ ** 理由是必填的 **——** ** ** 空白**直接拒绝 **。
    """

    #: 管理员 user_id。
    actor_id: str

    #: 被冒充的用户 user_id。
    target_id: str

    #: 理由 —— ** ** 必填 **，** ** 事后审计要看 **。
    reason: str

    #: 持续时间（秒）。
    duration_seconds: int = IMPERSONATION_MAX_DURATION_SECONDS

    def validate(self) -> None:
        """检查申请是否合法。

        Raises:
            ImpersonationError: 理由不合格 / 目标非法 / 时长超限
        """
        if self.actor_id == self.target_id:
            raise ImpersonationError(
                "impersonation_self",
                "不能冒充自己",
                400,
            )

        reason = self.reason.strip()
        if len(reason) < MIN_REASON_LENGTH:
            raise ImpersonationError(
                "impersonation_reason_required",
                f"必须给一个至少 {MIN_REASON_LENGTH} 个字的理由",
                400,
            )
        if len(reason) > MAX_REASON_LENGTH:
            raise ImpersonationError(
                "impersonation_reason_too_long",
                f"理由不能超过 {MAX_REASON_LENGTH} 个字",
                400,
            )

        if self.duration_seconds <= 0:
            raise ImpersonationError(
                "impersonation_duration_invalid",
                "持续时间必须大于 0",
                400,
            )
        if self.duration_seconds > IMPERSONATION_MAX_DURATION_SECONDS:
            raise ImpersonationError(
                "impersonation_duration_too_long",
                f"持续时间不能超过 {IMPERSONATION_MAX_DURATION_SECONDS} 秒",
                400,
            )


@dataclass(frozen=True, slots=True)
class ImpersonationSession:
    """一次冒充会话。

    ⚠️ ** 管理员身份**和**冒充身份**是分开的 **——
    ** ** ** 结束冒充 **⇒ ** ** 管理员身份**立刻回来 **。
    """

    #: 会话 id。
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    #: 管理员 user_id。
    actor_id: str = ""

    #: 被冒充的用户 user_id。
    target_id: str = ""

    #: 理由。
    reason: str = ""

    #: 开始时间。
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    #: 结束时间。
    ended_at: datetime | None = None

    #: 状态。
    state: ImpersonationState = ImpersonationState.ACTIVE

    def is_active(self, now: datetime | None = None) -> bool:
        """还生效吗。

        ⚠️ ** 到点自动失效 **——
        ** ** ** 「管理员忘了自己在冒充」**是常态 **。

        Args:
            now: 当前时间

        Returns:
            生效返回 `True`
        """
        if self.state is not ImpersonationState.ACTIVE:
            return False
        current = now or datetime.now(UTC)
        return current < self.expires_at

    @property
    def expires_at(self) -> datetime:
        """什么时候到期。

        Returns:
            到期时间
        """
        return self.started_at + timedelta(seconds=IMPERSONATION_MAX_DURATION_SECONDS)

    def end(self, now: datetime | None = None) -> ImpersonationSession:
        """结束这次冒充。

        Args:
            now: 当前时间

        Returns:
            结束后的会话（** 不可变 **，** ** 所以返回新的 **）

        Raises:
            ImpersonationError: 已经结束了
        """
        if self.state is not ImpersonationState.ACTIVE:
            raise ImpersonationError(
                "impersonation_not_active",
                "这次冒充已经结束了",
                409,
            )
        return ImpersonationSession(
            session_id=self.session_id,
            actor_id=self.actor_id,
            target_id=self.target_id,
            reason=self.reason,
            started_at=self.started_at,
            ended_at=now or datetime.now(UTC),
            state=ImpersonationState.ENDED,
        )


@dataclass(frozen=True, slots=True)
class ImpersonationGrant:
    """一次冒充的「凭证」。

    ⚠️ ** 为什么不是「直接改 session」**——
    ** ** ** ** 「管理员变成目标用户」**和**「管理员多了一个身份」**是两件事 **。

    ** ⇒ ** 冒充**是**叠加**在管理员身份之上的 **——
    ** ** ** 结束它 **⇒ ** ** 管理员身份**原样回来 **。
    """

    #: 冒充会话。
    session: ImpersonationSession

    #: 冒充身份的**会话 token**（** 落库的是哈希 **）。
    target_session_token_hash: str = ""

    #: 管理员自己的会话 token 哈希 —— ** ** 结束冒充时**要恢复它 **。
    actor_session_token_hash: str = ""

    def effective_user_id(self) -> str:
        """当前「实际上是谁」。

        Returns:
            冒充没过期 **⇒ ** 目标用户 **；** ** 否则**⇒ ** 管理员 **。
        """
        if self.session.is_active():
            return self.session.target_id
        return self.session.actor_id
