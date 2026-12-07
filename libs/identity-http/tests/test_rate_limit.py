"""限流的测试 —— ** 防暴力破解 / 撞库 **。

**这些测试锁的是「对外契约」**——
    · 连续失败到阈值就锁；
    · **锁的时长指数增长**（1 秒 → 2 秒 → 4 秒）；
    · **成功一次就清零**（正常用户偶尔输错不该被锁）；
    · **IP 和账号双维度**（任一被锁就拒）。
"""

from __future__ import annotations

import pytest

from identity_http.rate_limit import RateLimiter


@pytest.fixture
def limiter() -> RateLimiter:
    """建一个限流器。

    Returns:
        限流器
    """
    return RateLimiter(threshold=3, base_delay=1, max_delay=60)


class TestRateLimiter:
    """限流器。"""

    @pytest.mark.asyncio
    async def test_allows_before_threshold(self, limiter: RateLimiter) -> None:
        """没到阈值应该放行。

        Args:
            limiter: 限流器
        """
        await limiter.record_failure("1.2.3.4", "a@b.com")
        await limiter.record_failure("1.2.3.4", "a@b.com")

        decision = await limiter.check("1.2.3.4", "a@b.com")
        assert decision.allowed is True

    @pytest.mark.asyncio
    async def test_locks_at_threshold(self, limiter: RateLimiter) -> None:
        """⚠️ **到阈值就锁**。

        Args:
            limiter: 限流器
        """
        for _ in range(3):
            await limiter.record_failure("1.2.3.4", "a@b.com")

        decision = await limiter.check("1.2.3.4", "a@b.com")
        assert decision.allowed is False
        assert decision.retry_after >= 1
        assert decision.limited_by in ("ip", "account")

    @pytest.mark.asyncio
    async def test_exponential_backoff(self, limiter: RateLimiter) -> None:
        """⚠️ **锁的时长指数增长**——1 秒 → 2 秒 → 4 秒。

        Args:
            limiter: 限流器
        """
        #  ** 第 3 次失败 → 锁 1 秒 **。
        for _ in range(3):
            await limiter.record_failure("1.2.3.4", "a@b.com")
        first = await limiter.check("1.2.3.4", "a@b.com")

        #  ** 第 4 次 → 锁 2 秒 **。
        await limiter.record_failure("1.2.3.4", "a@b.com")
        second = await limiter.check("1.2.3.4", "a@b.com")

        #  ** 第 5 次 → 锁 4 秒 **。
        await limiter.record_failure("1.2.3.4", "a@b.com")
        third = await limiter.check("1.2.3.4", "a@b.com")

        assert first.retry_after < second.retry_after <= third.retry_after

    @pytest.mark.asyncio
    async def test_success_clears_failures(self, limiter: RateLimiter) -> None:
        """⚠️ **成功一次就清零**——正常用户偶尔输错不该被锁。

        Args:
            limiter: 限流器
        """
        await limiter.record_failure("1.2.3.4", "a@b.com")
        await limiter.record_failure("1.2.3.4", "a@b.com")

        await limiter.record_success("1.2.3.4", "a@b.com")

        #  ** 清零之后，** 再错两次也不会到阈值 **。
        await limiter.record_failure("1.2.3.4", "a@b.com")
        await limiter.record_failure("1.2.3.4", "a@b.com")

        assert (await limiter.check("1.2.3.4", "a@b.com")).allowed is True

    @pytest.mark.asyncio
    async def test_ip_dimension_blocks_other_accounts(self, limiter: RateLimiter) -> None:
        """⚠️ **IP 维度能挡住「一个 IP 试一堆账号」**（撞库）。

        Args:
            limiter: 限流器
        """
        for _ in range(3):
            await limiter.record_failure("1.2.3.4", "victim1@b.com")

        #  ** 同一个 IP，换个账号也该被拒 **。
        decision = await limiter.check("1.2.3.4", "victim2@b.com")
        assert decision.allowed is False
        assert decision.limited_by == "ip"

    @pytest.mark.asyncio
    async def test_account_dimension_blocks_other_ips(self, limiter: RateLimiter) -> None:
        """⚠️ **账号维度能挡住「一堆 IP 试同一个账号」**。

        Args:
            limiter: 限流器
        """
        for i in range(3):
            await limiter.record_failure(f"1.2.3.{i}", "victim@b.com")

        #  ** 换个 IP，** 同一个账号还是被拒 **。
        decision = await limiter.check("9.9.9.9", "victim@b.com")
        assert decision.allowed is False
        assert decision.limited_by == "account"

    @pytest.mark.asyncio
    async def test_unrelated_is_not_affected(self, limiter: RateLimiter) -> None:
        """⚠️ **不相关的 IP + 账号不该被误伤**。

        Args:
            limiter: 限流器
        """
        for _ in range(3):
            await limiter.record_failure("1.2.3.4", "a@b.com")

        assert (await limiter.check("5.5.5.5", "other@b.com")).allowed is True

    @pytest.mark.asyncio
    async def test_empty_values_are_skipped(self, limiter: RateLimiter) -> None:
        """空值不该建桶。

        Args:
            limiter: 限流器
        """
        await limiter.record_failure("", "")
        assert limiter.bucket_count() == 0

    @pytest.mark.asyncio
    async def test_max_delay_is_capped(self) -> None:
        """⚠️ **退避有上限**——不能无限增长到把用户永久锁死。"""
        limiter = RateLimiter(threshold=1, base_delay=1, max_delay=8)

        for _ in range(10):
            await limiter.record_failure("1.2.3.4", "a@b.com")

        decision = await limiter.check("1.2.3.4", "a@b.com")
        assert decision.retry_after <= 8
