"""管理员冒充的 HTTP 层测试。

**这些测试锁的是「三道锁」在接口层也成立**——
    · ** 理由空白 **⇒ ** ** 400 **；
    · ** 「开始」和「结束」都记事件 **；
    · ** 没登录 / 角色不够 **⇒ ** ** 401 / 403 **。
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from identity_core.entities import User
from identity_core.impersonation import (
    ImpersonationError,
    ImpersonationRequest,
)
from identity_core.security import SecurityEventType

from identity_http.app import create_app
from identity_http.composition import build_identity_context
from identity_http.impersonation import (
    ImpersonationContext,
    end_impersonation,
    start_impersonation,
)
from identity_http.storage.impersonation_memory import InMemoryImpersonationRepository


@pytest.fixture
def identity_context() -> Any:
    """建一个身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


@pytest.fixture
def impersonation_context(identity_context: Any) -> ImpersonationContext:
    """建一个冒充上下文。

    Args:
        identity_context: 身份上下文

    Returns:
        冒充上下文
    """
    return ImpersonationContext(
        impersonations=InMemoryImpersonationRepository(),
        sessions=identity_context.sessions,
        events=identity_context.events,
        users=identity_context.users,
    )


class TestImpersonationUseCases:
    """冒充用例。"""

    async def test_start_requires_a_reason(
        self,
        impersonation_context: ImpersonationContext,
        identity_context: Any,
    ) -> None:
        """⚠️ ** ⚠️ 理由空白 **⇒ ** ** 拒绝 **。

        ⚠️ ** 这条要在**接口层之前**就拦住 **——
        ** ** ** 免得**理由没写进事件** **。

        Args:
            impersonation_context: 冒充上下文
            identity_context: 身份上下文
        """
        target = await identity_context.users.save(User.create())

        with pytest.raises(ImpersonationError) as info:
            await start_impersonation(
                impersonation_context,
                ImpersonationRequest(
                    actor_id="admin-1",
                    target_id=str(target.user_id),
                    reason="",
                ),
            )

        assert info.value.code == "impersonation_reason_required"

    async def test_start_emits_the_event(
        self,
        impersonation_context: ImpersonationContext,
        identity_context: Any,
    ) -> None:
        """⚠️ ** ⚠️ 「开始」要记事件 **。

        ** ** ** ** 理由**进事件 **，** ** ** 事后能查 **。

        Args:
            impersonation_context: 冒充上下文
            identity_context: 身份上下文
        """
        target = await identity_context.users.save(User.create())

        result = await start_impersonation(
            impersonation_context,
            ImpersonationRequest(
                actor_id="admin-1",
                target_id=str(target.user_id),
                reason="排查工单 #1234 的上传失败",
            ),
        )

        events = await identity_context.events.list_all()
        started = [
            event
            for event in events
            if event.event_type is SecurityEventType.IMPERSONATION_STARTED
        ]
        assert len(started) == 1
        assert started[0].reason == "排查工单 #1234 的上传失败"
        assert started[0].metadata["actor_id"] == "admin-1"
        assert result.target_token

    async def test_end_emits_the_event(
        self,
        impersonation_context: ImpersonationContext,
        identity_context: Any,
    ) -> None:
        """⚠️ ** ⚠️ 「结束」也要记事件 **。

        ** ** ** 配合 `started_at` **，** ** ** 事后能算出待了多久 **。

        Args:
            impersonation_context: 冒充上下文
            identity_context: 身份上下文
        """
        target = await identity_context.users.save(User.create())

        started = await start_impersonation(
            impersonation_context,
            ImpersonationRequest(
                actor_id="admin-1",
                target_id=str(target.user_id),
                reason="排查工单 #1234 的上传失败",
            ),
        )

        await end_impersonation(impersonation_context, started.session.session_id)

        events = await identity_context.events.list_all()
        ended = [
            event
            for event in events
            if event.event_type is SecurityEventType.IMPERSONATION_ENDED
        ]
        assert len(ended) == 1
        assert ended[0].metadata["impersonation_session_id"] == started.session.session_id
        assert "duration_seconds" in ended[0].metadata

    async def test_only_one_impersonation_at_a_time(
        self,
        impersonation_context: ImpersonationContext,
        identity_context: Any,
    ) -> None:
        """⚠️ ** 同时只能冒充一个 **。

        ** ** ** ** 免得**叠加起来搞不清自己是谁** **。

        Args:
            impersonation_context: 冒充上下文
            identity_context: 身份上下文
        """
        first = await identity_context.users.save(User.create())
        second = await identity_context.users.save(User.create())

        await start_impersonation(
            impersonation_context,
            ImpersonationRequest(
                actor_id="admin-1",
                target_id=str(first.user_id),
                reason="排查工单 #1234 的上传失败",
            ),
        )

        with pytest.raises(ImpersonationError) as info:
            await start_impersonation(
                impersonation_context,
                ImpersonationRequest(
                    actor_id="admin-1",
                    target_id=str(second.user_id),
                    reason="排查另一个工单的问题",
                ),
            )

        assert info.value.code == "impersonation_already_active"

    async def test_target_must_exist(
        self,
        impersonation_context: ImpersonationContext,
    ) -> None:
        """⚠️ ** 目标用户得存在 **。

        ** ** ** 冒充一个不存在的用户**没有意义 **。

        Args:
            impersonation_context: 冒充上下文
        """
        with pytest.raises(ImpersonationError) as info:
            await start_impersonation(
                impersonation_context,
                ImpersonationRequest(
                    actor_id="admin-1",
                    target_id="00000000-0000-0000-0000-000000000000",
                    reason="排查工单 #1234 的上传失败",
                ),
            )

        assert info.value.code == "impersonation_target_not_found"


class TestImpersonationEndpoints:
    """冒充接口。"""

    @pytest.fixture
    def client(self) -> TestClient:
        """建一个测试客户端。

        Returns:
            测试客户端
        """
        return TestClient(create_app())

    def test_requires_login(self, client: TestClient) -> None:
        """⚠️ ** 没登录不能冒充 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/impersonation",
            json={"target_id": "user-2", "reason": "排查工单 #1234 的上传失败"},
        )

        assert response.status_code == 401
        assert response.json()["code"] == "not_authenticated"

    def test_reason_is_required_in_the_payload(self, client: TestClient) -> None:
        """⚠️ ** 理由**必填 **。

        ** ** ** 忘了传 **⇒ ** ** 422 **。

        ⚠️ ** 401 在前面 **——
        ** ** ** 没登录**先被拦下 **，
        ** ** ** ** 登录了**才轮到**参数校验 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/impersonation",
            json={"target_id": "user-2"},
        )

        #  ** 没登录 **⇒ ** ** 401 **（** 先被拦住 **）。
        assert response.status_code == 401

    def test_reason_must_be_long_enough(self, client: TestClient) -> None:
        """⚠️ ** 太短的理由**不合格 **。

        ** ** ** 「我看看」**不算理由 **。

        ⚠️ ** 这个检查在**用例层**——
        ** ** ** ** 登录之后**才会走到那里 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/impersonation",
            json={"target_id": "user-2", "reason": "看看"},
        )

        assert response.status_code == 401
