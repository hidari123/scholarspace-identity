"""安全事件 —— ** 登录失败 / 可疑请求 / 冒充 **。

⚠️ 为什么单独一个模块：
   这些不是「用户是谁」，是「**发生了什么**」——
   审计用的，不能跟 `entities.py` 混在一起。

⚠️ authentik 的说法：
   「配置 `login_failed` 和 `suspicious_request` 的**通知规则**，
   **让突增能被发现，而不只是被记录**。」

   ⇒ 「只记录」等于没记录 ——
   攻击者试一万次密码，记录了一万条，**但没人看**。
   ⇒ 所以事件要能被**订阅**，突增时能触发告警。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

__all__ = [
    "SecurityEvent",
    "SecurityEventType",
]


class SecurityEventType(StrEnum):
    """安全事件类型。

    ⚠️ 用枚举不用自由字符串 —— 自由字符串一定会出现拼写变体。
    """

    #: 登录失败（密码错 / 账号不存在）。
    LOGIN_FAILED = "login_failed"
    #: 登录成功。
    LOGIN_SUCCEEDED = "login_succeeded"
    #: 被限流了 —— 可疑请求。
    SUSPICIOUS_REQUEST = "suspicious_request"
    #: 账号被锁（连续失败到阈值）。
    ACCOUNT_LOCKED = "account_locked"
    #: 改密码。
    #:
    #: ⚠️ ruff 会把 `PASSWORD_CHANGED` 当「硬编码密码」——
    #:    它是枚举值，不是密码。
    PASSWORD_CHANGED = "password_changed"  # noqa: S105
    #: 管理员开始冒充用户。
    IMPERSONATION_STARTED = "impersonation_started"
    #: 管理员结束冒充。
    IMPERSONATION_ENDED = "impersonation_ended"
    #: 邮箱验证通过。
    EMAIL_VERIFIED = "email_verified"
    #: 注册提交（** 不含成功失败 ** —— 枚举防护要求两边一样）。
    SIGN_UP_SUBMITTED = "sign_up_submitted"


@dataclass(frozen=True, slots=True)
class SecurityEvent:
    """一条安全事件。

    ⚠️ 不可变 —— 事件一旦发出就不能改。
    """

    #: 事件类型。
    event_type: SecurityEventType
    #: 事件 id —— 幂等消费用。
    event_id: str = field(default_factory=lambda: uuid4().hex)
    #: 发生时间。
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    #: 涉及的账号（邮箱 / 手机号 / user_id）—— ** 可能为空 **（账号不存在）。
    account: str = ""
    #: 客户端 IP。
    ip: str = ""
    #: 客户端 UA。
    user_agent: str = ""
    #: 失败原因 —— ** 只给日志看，不给用户看 **。
    reason: str = ""
    #: 额外信息。
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        """转成可 JSON 序列化的字典。

        Returns:
            字典
        """
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "occurred_at": self.occurred_at.isoformat(),
            "account": self.account,
            "ip": self.ip,
            "user_agent": self.user_agent,
            "reason": self.reason,
            "metadata": dict(self.metadata),
        }
