"""退出传播用例 —— ** 通知各站作废本地会话 **。

=====================================================================
两个用例
=====================================================================

| 用例 | 干什么 |
|---|---|
| `register_logout_subscriber` | ** 登记站的回调地址 **|
| `propagate_logout` | ** 通知所有订阅方 **|

=====================================================================
⚠️ 为什么用 HTTP 回调而不是消息队列
=====================================================================

** 各站独立部署 **——
** ** 消息队列要各站都连上去 **，
** ** 运维成本高 **（** 要起 Redis / Kafka **）。

** ⇒ HTTP 回调更简单 **——
** ** 各站暴露一个端点，** identity 打过去就行 **。
** ** 各站挂了只是这次通知失败，** 不影响别的站 **。

** ⇒ 这跟「事件驱动」的思路一致 **——
** ** 只是传输层用 HTTP 而不是消息队列 **。
"""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
from identity_core.logout_propagation import (
    LogoutEvent,
    LogoutSubscriber,
    SubscriberRegistry,
)

#: HTTP 2xx / 3xx 都算「通知成功」。
_HTTP_SUCCESS_THRESHOLD = 300

__all__ = [
    "LogoutPropagationError",
    "LogoutPropagationResult",
    "propagate_logout",
    "register_logout_subscriber",
]


class LogoutPropagationError(Exception):
    """退出传播的失败。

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


@dataclass(frozen=True, slots=True)
class LogoutPropagationResult:
    """传播的结果。

    ⚠️ **「失败的站」也要记下来 **——
    ** ** 静默失败最可怕 **，
    ** ** 用户以为退出了，** 那个站还能用 **。
    """

    #: 通知成功几个。
    notified: int = 0
    #: 通知失败几个。
    failed: int = 0
    #: 失败明细 —— ** client_id + 原因 **。
    failures: tuple[tuple[str, str], ...] = ()


def register_logout_subscriber(
    registry: SubscriberRegistry,
    client_id: str,
    callback_url: str,
    secret: str = "",
    display_name: str = "",
) -> LogoutSubscriber:
    """登记一个订阅者。

    ⚠️ ** callback_url 必须校验 **——
    ** ** 不然 identity 会往任意地址发 POST **（** SSRF **）。

    Args:
        registry: 订阅者登记表
        client_id: 站的 client id
        callback_url: 回调地址
        secret: 回调用的密钥
        display_name: 站的名字

    Returns:
        订阅信息

    Raises:
        LogoutPropagationError: client_id 空 / 回调地址不合法
    """
    if not client_id.strip():
        raise LogoutPropagationError("invalid_client_id", "client id 不能为空", 400)

    if not callback_url.startswith(("http://", "https://")):
        raise LogoutPropagationError(
            "invalid_callback_url",
            "回调地址必须是 http/https",
            400,
        )

    subscriber = LogoutSubscriber(
        client_id=client_id.strip(),
        callback_url=callback_url,
        secret=secret,
        display_name=display_name or client_id.strip(),
    )
    registry.register(subscriber)
    return subscriber


def canonical_payload(event: LogoutEvent) -> str:
    """算事件的「规范化 JSON」。

    ⚠️ ⚠️ ** 两端必须算出一模一样的字节 ** ⚠⚠️
    ** 不然签名对不上 **——** 站会拒掉合法的通知 **。

    ** ⇒ 规则 **：
    - ** 键排序 **（** `sort_keys=True` **）——
    ** ** 不然两边的字段顺序可能不同 **；
    - ** 不加空格 **（** `separators=(",", ":")` **）；
    - ** 不转义中文 **（** `ensure_ascii=False` **）。

    Args:
        event: 退出事件

    Returns:
        规范化的 JSON 串
    """
    return json.dumps(
        event.to_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _sign(payload: str, secret: str) -> str:
    """给负载签名。

    ⚠️ **各站要验这个签名 **——
    ** ** 不验的话，** 任何人都能让站作废别人的会话 **。

    Args:
        payload: 请求体
        secret: 站的密钥

    Returns:
        签名的 hex
    """
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


async def propagate_logout(
    registry: SubscriberRegistry,
    event: LogoutEvent,
    client_factory: Callable[..., Any] | None = None,
) -> LogoutPropagationResult:
    """通知所有订阅方（** 异步版 **）。

    ⚠️ **一个站失败不影响别的站 **——
    ** ** 「尽量通知」**，** 不是「全部成功才成功」 **。

    Args:
        registry: 订阅者登记表
        event: 退出事件
        client_factory: httpx client 的工厂（** 测试用 **）

    Returns:
        传播结果
    """
    subscriber_list = registry.all()
    if not subscriber_list:
        return LogoutPropagationResult(notified=0, failed=0, failures=())

    payload = canonical_payload(event)
    failures: list[tuple[str, str]] = []
    notified = 0

    factory = client_factory or httpx.AsyncClient

    async with factory(timeout=10.0) as client:
        for subscriber in subscriber_list:
            try:
                headers = {"Content-Type": "application/json"}
                if subscriber.secret:
                    headers["X-Scholar-Signature"] = _sign(payload, subscriber.secret)

                response = await client.post(
                    subscriber.callback_url,
                    content=payload.encode("utf-8"),
                    headers=headers,
                )

                if response.status_code < _HTTP_SUCCESS_THRESHOLD:
                    notified += 1
                else:
                    failures.append(
                        (subscriber.client_id, f"HTTP {response.status_code}")
                    )
            except Exception as exc:  # noqa: BLE001
                #  ** ⚠️ 一个站失败不影响别的站 **。
                failures.append((subscriber.client_id, str(exc)))

    return LogoutPropagationResult(
        notified=notified,
        failed=len(failures),
        failures=tuple(failures),
    )
