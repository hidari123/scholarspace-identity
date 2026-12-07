"""安全事件的测试 —— ** 突增要能被发现 **。

**这些测试锁的是「对外契约」**——
    · 登录失败 / 成功 / 被限流都要发事件；
    · **订阅者能收到**（** 告警的基础 **）；
    · **订阅者抛异常不能影响主流程**。
"""

from __future__ import annotations

import json

import pytest
from identity_core.security import SecurityEvent, SecurityEventType

from identity_http.storage.identity_memory import InMemorySecurityEventRepository


@pytest.fixture
def repository() -> InMemorySecurityEventRepository:
    """建一个安全事件仓储。

    Returns:
        仓储
    """
    return InMemorySecurityEventRepository()


class TestSecurityEvents:
    """安全事件。"""

    @pytest.mark.asyncio
    async def test_record_and_query(self, repository: InMemorySecurityEventRepository) -> None:
        """记了能查到。

        Args:
            repository: 仓储
        """
        await repository.record(
            SecurityEvent(
                event_type=SecurityEventType.LOGIN_FAILED,
                account="a@b.com",
                ip="1.2.3.4",
                reason="invalid_credentials",
            )
        )

        assert repository.count() == 1
        assert repository.count("login_failed") == 1
        assert repository.count("login_succeeded") == 0

    @pytest.mark.asyncio
    async def test_subscriber_receives_events(
        self,
        repository: InMemorySecurityEventRepository,
    ) -> None:
        """⚠️ **订阅者能收到** —— ** 这是告警的基础 **。

        Args:
            repository: 仓储
        """
        received: list[SecurityEvent] = []
        repository.subscribe(received.append)

        await repository.record(
            SecurityEvent(event_type=SecurityEventType.LOGIN_FAILED, account="a@b.com")
        )

        assert len(received) == 1
        assert received[0].event_type is SecurityEventType.LOGIN_FAILED

    @pytest.mark.asyncio
    async def test_broken_subscriber_does_not_break_recording(
        self,
        repository: InMemorySecurityEventRepository,
    ) -> None:
        """⚠️ **订阅者抛异常不能影响记录**。

        ** 否则一个坏掉的告警会让登录失败都记不上 **。

        Args:
            repository: 仓储
        """
        received: list[SecurityEvent] = []

        def broken(_event: SecurityEvent) -> None:
            raise RuntimeError("告警服务挂了")

        repository.subscribe(broken)
        repository.subscribe(received.append)

        await repository.record(
            SecurityEvent(event_type=SecurityEventType.LOGIN_FAILED, account="a@b.com")
        )

        #  ** 事件还是记上了 **。
        assert repository.count() == 1
        #  ** 后面的订阅者还是收到了 **。
        assert len(received) == 1

    @pytest.mark.asyncio
    async def test_unsubscribe(self, repository: InMemorySecurityEventRepository) -> None:
        """摘掉订阅者后不再收到。

        Args:
            repository: 仓储
        """
        received: list[SecurityEvent] = []
        repository.subscribe(received.append)
        repository.unsubscribe(received.append)

        await repository.record(SecurityEvent(event_type=SecurityEventType.LOGIN_FAILED))

        assert len(received) == 0

    @pytest.mark.asyncio
    async def test_bounded_memory(self) -> None:
        """⚠️ **内存版不能无限增长**。

        ** 否则被攻击时内存会爆 **。
        """
        repository = InMemorySecurityEventRepository()

        for i in range(InMemorySecurityEventRepository.MAX_EVENTS + 100):
            await repository.record(
                SecurityEvent(event_type=SecurityEventType.LOGIN_FAILED, account=f"a{i}@b.com")
            )

        assert repository.count() <= InMemorySecurityEventRepository.MAX_EVENTS

    def test_event_serializable(self) -> None:
        """事件要能 JSON 序列化（** 推 webhook 用 **）。"""
        event = SecurityEvent(
            event_type=SecurityEventType.SUSPICIOUS_REQUEST,
            account="a@b.com",
            ip="1.2.3.4",
            reason="被限流",
        )

        payload = json.dumps(event.to_dict(), ensure_ascii=False)
        assert "suspicious_request" in payload
        assert "a@b.com" in payload
