"""限流 —— ** 防暴力破解 / 撞库 **。

=====================================================================
为什么需要
=====================================================================

** 实测：后端搜 `rate_limit` = 零结果 **。
** ** 前端错误映射里有 `rate_limited`，但后端从来不发这个码 **。

** ⇒ 攻击者可以无限次试密码 **。

** ⇒ authentik 的说法 **——
> 「组合这些控制来拖慢凭证填充（credential stuffing）」

=====================================================================
authentik 的组合（⚠️ 我们先做前两个）
=====================================================================

| 控制 | 作用 | 我们做吗 |
|---|---|---|
| **Reputation policy** | 失败 −1、成功 +1，低于阈值就挑战 | ✅ ** 做成限流 ** |
| **指数退避** | 1 秒 → 2 秒 → 4 秒 | ✅ |
| **CAPTCHA stage** | 挑战可疑请求 | ⏳ 后面再说 |
| **GeoIP policy** | 限制登录地区 | ❌ 暂不做 |
| **`login_failed` 通知** | 突增要能被发现 | ✅ ** A4 做 ** |

=====================================================================
⚠️ 为什么按「IP + 账号」双维度
=====================================================================

** 只按 IP **——
** ** 攻击者换 IP 就绕过了 **；
** ** 而且 NAT 后面的一堆正常用户会被误伤 **。

** 只按账号 **——
** ** 攻击者可以拿一个账号去试一堆密码 **，
** ** 但也可以拿一堆账号试一个密码（** 撞库 **）**。

** ⇒ 两个维度都要 **：
- ** IP 维度 ** —— ** 挡「一个 IP 试一堆账号」**；
- ** ** 账号维度 ** —— ** 挡「一个账号被试一堆密码」**。
"""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass

__all__ = [
    "RateLimitBucket",
    "RateLimitDecision",
    "RateLimiter",
]


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    """限流的判定结果。"""

    #: 是否放行。
    allowed: bool
    #: 还要等几秒（** 不放行时 **）。
    retry_after: int = 0
    #: 剩下的次数（** 放行时 **）。
    remaining: int = 0
    #: 哪个维度被限了（** 排查用 **）。
    limited_by: str = ""


@dataclass
class RateLimitBucket:
    """一个「桶」—— 某个维度（IP / 账号）当前的失败情况。

    ** ⚠️ 用「连续失败次数」而不是「总次数」**——
    ** ** 成功一次就清零 **，
    ** ** 否则正常用户偶尔输错密码几次就被锁了 **。
    """

    #: 连续失败几次。
    failures: int = 0
    #: 上次失败的时间（** Unix 秒 **）。
    last_failure_at: float = 0.0
    #: 锁到什么时候（** Unix 秒 **）—— ** 0 = 没锁 **。
    locked_until: float = 0.0

    def is_locked(self, now: float) -> bool:
        """当前是否被锁。

        Args:
            now: 当前时间（** Unix 秒 **）

        Returns:
            被锁返回 `True`
        """
        return self.locked_until > now


class RateLimiter:
    """限流器。

    ** ⚠️ 内存实现 **——
    ** ** 多进程 / 多实例部署要换成 Redis **，
    ** ** 否则每个进程各算各的，等于没限 **。
    """

    __slots__ = ("_base_delay", "_buckets", "_lock", "_max_delay", "_threshold")

    def __init__(
        self,
        threshold: int = 5,
        base_delay: int = 1,
        max_delay: int = 300,
    ) -> None:
        """建限流器。

        Args:
            threshold: 连续失败几次开始限
            base_delay: 第一次锁定的秒数
            max_delay: 最长锁多少秒
        """
        self._threshold = threshold
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._buckets: dict[str, RateLimitBucket] = {}
        self._lock = asyncio.Lock()

    def _key(self, scope: str, value: str) -> str:
        """拼桶的 key。

        Args:
            scope: 维度（** `ip` / `account` **）
            value: 值

        Returns:
            key
        """
        return f"{scope}:{value}"

    async def check(self, ip: str, account: str) -> RateLimitDecision:
        """检查能不能试。

        ** ⚠️ IP 和账号**都**要查**——
        ** ** 任一维度被锁就拒绝 **。

        Args:
            ip: 客户端 IP
            account: 账号标识（** 邮箱 / 手机号 **）

        Returns:
            判定结果
        """
        now = time.time()

        async with self._lock:
            for scope, value in (("ip", ip), ("account", account)):
                if not value:
                    continue

                bucket = self._buckets.get(self._key(scope, value))
                if bucket is None:
                    continue

                if bucket.is_locked(now):
                    return RateLimitDecision(
                        allowed=False,
                        retry_after=max(1, math.ceil(bucket.locked_until - now)),
                        limited_by=scope,
                    )

        return RateLimitDecision(allowed=True, remaining=self._threshold)

    async def record_failure(self, ip: str, account: str) -> None:
        """记一次失败。

        ** ⚠️ 超过阈值就锁定，** 锁的时长指数增长 **——
        ** ** 1 秒 → 2 秒 → 4 秒 → 8 秒 … **（** 上限 `max_delay` **）。

        Args:
            ip: 客户端 IP
            account: 账号标识
        """
        now = time.time()

        async with self._lock:
            for scope, value in (("ip", ip), ("account", account)):
                if not value:
                    continue

                key = self._key(scope, value)
                bucket = self._buckets.get(key)
                if bucket is None:
                    bucket = RateLimitBucket()
                    self._buckets[key] = bucket

                bucket.failures += 1
                bucket.last_failure_at = now

                if bucket.failures >= self._threshold:
                    #  ** 指数退避 **——
                    #   ** 第 5 次失败锁 1 秒，第 6 次 2 秒，第 7 次 4 秒…**
                    over = bucket.failures - self._threshold
                    delay = min(self._base_delay * (2**over), self._max_delay)
                    bucket.locked_until = now + delay

    async def record_success(self, ip: str, account: str) -> None:
        """记一次成功 —— ** 清零连续失败 **。

        ** ⚠️ 为什么清零 **——
        ** ** 正常用户偶尔输错密码几次不该被锁 **。
        ** ** 「连续失败」才是攻击信号 **。

        Args:
            ip: 客户端 IP
            account: 账号标识
        """
        async with self._lock:
            for scope, value in (("ip", ip), ("account", account)):
                if not value:
                    continue
                self._buckets.pop(self._key(scope, value), None)

    async def reset(self) -> None:
        """清空所有桶 —— ** 测试用 **。"""
        async with self._lock:
            self._buckets.clear()

    def bucket_count(self) -> int:
        """当前有几个桶。

        Returns:
            数量
        """
        return len(self._buckets)
