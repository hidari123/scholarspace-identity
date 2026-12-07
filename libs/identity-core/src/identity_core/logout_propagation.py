"""退出传播 —— **「退出所有设备」的跨站机制**。

=====================================================================
为什么需要这一层
=====================================================================

** 现状 **——
** 「退出登录」只退了 identity 自己的会话 **——
** ** 其它站（paper / slides / community）的会话还在 **。

** ⇒ 用户点了「退出登录」，** 到别的站还是登着的 **——
** ** 这是「无差异」的破口 **。

=====================================================================
方案：订阅 + 通知
=====================================================================

** 各站订阅 **（** 登记自己的回调地址 **）**：
```
identity 服务                              站
─────────────                              ──
用户点「退出所有设备」
   ↓
撤销 identity 的全部会话
   ↓
发事件：user.logged_out(user_id)
   ↓
POST 各站的 /session/revoke ──────────────→  站删掉该用户的本地会话
```

** ⇒ 各站独立部署也能用 **——
** ** 就是一个 HTTP 回调 **，** 不需要 Redis / Kafka **。

=====================================================================
为什么不直接写各站的库
=====================================================================

** ❌ 聚合站去写各站的库 **——
** ** 5 次写操作，** 其中 3 个失败怎么办 **？
** ** 各站独立部署，** 聚合站连得上它们的库吗 **？
** ** 租户隔离怎么保证 **？

** ⇒ 事件驱动是业界标准做法 **——
** ** 一次写入，** 各站最终一致 **。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

__all__ = [
    "LOGOUT_EVENT_TYPE",
    "LogoutEvent",
    "LogoutSubscriber",
    "SubscriberRegistry",
]

#: 退出事件的类型名 —— ** 跨端契约 **。
#:
#: ⚠️ **跟 `identity-core` 的 `UserRegistered` 一个套路 **——
#: ** `identity.user_registered` / `identity.user_logged_in` **，
#: ** ** 这里加一个 `identity.user_logged_out` **。
LOGOUT_EVENT_TYPE = "identity.user_logged_out"


@dataclass(frozen=True, slots=True)
class LogoutSubscriber:
    """一个订阅者 —— ** 某个站的回调地址 **。

    ⚠️ **只存回调地址**——
    ** ** identity 不知道订阅方是谁 **，
    ** ** 不知道它有没有自己的数据库 **。
    """

    #: 站的 client id —— ** 跟跨站授权用同一个标识 **。
    client_id: str
    #: 回调地址 —— ** identity 通知它时 POST 到这儿 **。
    callback_url: str
    #: 回调用的密钥 —— ** identity 签名用 **。
    secret: str = ""
    #: 站的名字（** 审计用 **）。
    display_name: str = ""


@dataclass(frozen=True, slots=True)
class LogoutEvent:
    """「用户退出了」的事件。

    ⚠️ **只带最少的信息**——
    ** ** 各站只需要知道「哪个 user_id 的会话要作废」**。
    """

    #: 用户 id。
    user_id: str
    #: 退出的范围 —— ** 只退当前设备 / 退出所有设备 **。
    scope: str = "all"
    #: 发生时间。
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, str]:
        """转成可 JSON 序列化的字典。

        Returns:
            负载
        """
        return {
            "event_type": LOGOUT_EVENT_TYPE,
            "user_id": self.user_id,
            "scope": self.scope,
            "occurred_at": self.occurred_at.isoformat(),
        }


@dataclass
class SubscriberRegistry:
    """订阅者登记表。

    ⚠️ **内存实现**——
    ** ** 生产环境从数据库读 **（** 或者从环境变量读 **）。
    """

    #: client id → 订阅信息。
    subscribers: dict[str, LogoutSubscriber] = field(default_factory=dict)

    def register(self, subscriber: LogoutSubscriber) -> None:
        """登记一个订阅者。

        ⚠️ **同一个 client_id 重复登记会覆盖 **——
        ** ** 站点重配了回调地址，** 新的生效 **。

        Args:
            subscriber: 订阅信息
        """
        self.subscribers[subscriber.client_id] = subscriber

    def get(self, client_id: str) -> LogoutSubscriber | None:
        """按 client id 查订阅者。

        Args:
            client_id: 站的 client id

        Returns:
            订阅信息；没登记返回 `None`
        """
        return self.subscribers.get(client_id)

    def unregister(self, client_id: str) -> None:
        """注销一个订阅者。

        Args:
            client_id: 站的 client id
        """
        self.subscribers.pop(client_id, None)

    def all(self) -> tuple[LogoutSubscriber, ...]:
        """所有订阅者。

        Returns:
            订阅者列表
        """
        return tuple(self.subscribers.values())
