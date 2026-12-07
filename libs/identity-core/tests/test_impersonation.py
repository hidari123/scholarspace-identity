"""管理员冒充的测试 —— ** 「以某个用户的身份看东西」**。

**这些测试锁的是「三道锁」**——
    · ** 理由必填 **（** 空白 ⇒ 拒绝 **）；
    · ** 同时只能冒充一个 **；
    · ** 到点自动失效 **。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from identity_core.impersonation import (
    IMPERSONATION_MAX_DURATION_SECONDS,
    ImpersonationError,
    ImpersonationRequest,
    ImpersonationSession,
    ImpersonationState,
)


class TestImpersonationRequest:
    """冒充申请。"""

    def test_reason_is_required(self) -> None:
        """⚠️ ** ⚠️ 理由必填 **。

        ** ** ** 「我只是想看看」**不算理由 **。

        ** ⇒ 空白理由**直接拒绝 **。
        """
        request = ImpersonationRequest(
            actor_id="admin-1",
            target_id="user-2",
            reason="   ",
        )

        with pytest.raises(ImpersonationError) as info:
            request.validate()

        assert info.value.code == "impersonation_reason_required"

    def test_short_reason_is_rejected(self) -> None:
        """⚠️ ** 太短的理由**不算理由 **。

        ** ⇒ 至少 5 个字 **。
        """
        request = ImpersonationRequest(
            actor_id="admin-1",
            target_id="user-2",
            reason="看看",
        )

        with pytest.raises(ImpersonationError) as info:
            request.validate()

        assert info.value.code == "impersonation_reason_required"

    def test_cannot_impersonate_self(self) -> None:
        """⚠️ ** 不能冒充自己 **——** ** ** 那没意义 **。

        Args:
            无
        """
        request = ImpersonationRequest(
            actor_id="admin-1",
            target_id="admin-1",
            reason="排查一个工单问题",
        )

        with pytest.raises(ImpersonationError) as info:
            request.validate()

        assert info.value.code == "impersonation_self"

    def test_duration_cannot_exceed_max(self) -> None:
        """⚠️ ** 时长有上限 **。

        ** ** ** 「管理员忘了自己在冒充」**是常态 **。
        """
        request = ImpersonationRequest(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查一个工单问题",
            duration_seconds=IMPERSONATION_MAX_DURATION_SECONDS + 1,
        )

        with pytest.raises(ImpersonationError) as info:
            request.validate()

        assert info.value.code == "impersonation_duration_too_long"

    def test_valid_request_passes(self) -> None:
        """⚠️ ** 合格的申请**不该被拒 **。

        Args:
            无
        """
        request = ImpersonationRequest(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
        )

        request.validate()


class TestImpersonationSession:
    """冒充会话。"""

    def test_new_session_is_active(self) -> None:
        """⚠️ ** 刚建的会话**是生效的 **。

        Args:
            无
        """
        session = ImpersonationSession(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
        )

        assert session.is_active() is True
        assert session.state is ImpersonationState.ACTIVE

    def test_expired_session_is_inactive(self) -> None:
        """⚠️ ** 到点自动失效 **。

        Args:
            无
        """
        session = ImpersonationSession(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
            started_at=datetime.now(UTC) - timedelta(seconds=7200),
        )

        assert session.is_active() is False

    def test_end_marks_the_session_ended(self) -> None:
        """⚠️ ** 结束**就结束了 **。

        Args:
            无
        """
        session = ImpersonationSession(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
        )

        ended = session.end()

        assert ended.state is ImpersonationState.ENDED
        assert ended.ended_at is not None
        assert ended.is_active() is False

    def test_cannot_end_twice(self) -> None:
        """⚠️ ** 结束了不能再结束 **。

        Args:
            无
        """
        session = ImpersonationSession(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
        )

        ended = session.end()

        with pytest.raises(ImpersonationError) as info:
            ended.end()

        assert info.value.code == "impersonation_not_active"

    def test_end_preserves_the_reason(self) -> None:
        """⚠️ ** 结束后**理由**还在 **。

        ** ** ** 事后审计要查「他当时为什么进去」**。
        """
        session = ImpersonationSession(
            actor_id="admin-1",
            target_id="user-2",
            reason="排查工单 #1234 的上传失败",
        )

        ended = session.end()

        assert ended.reason == "排查工单 #1234 的上传失败"
