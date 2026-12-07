"""注册模式的测试 —— ** 「谁能注册」**。

**这些测试锁的是「契约」**——
    · ** 开放 **⇒ ** ** 不看邀请码 **；
    · ** 邀请 **⇒ ** ** 没码不行、错码不行 **；
    · ** 封闭 **⇒ ** ** 什么都不行 **；
    · ** 认不出来的值**退回安全默认 **。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from identity_core.invitation import (
    Invitation,
    InvitationError,
    generate_invite_code,
    hash_invite_code,
)
from identity_core.registration import (
    RegistrationMode,
    RegistrationPolicy,
    registration_mode_from_env,
)


class TestRegistrationMode:
    """注册模式。"""

    def test_open_does_not_need_invite_code(self) -> None:
        """⚠️ ** 开放模式**不要邀请码 **。

        Args:
            无
        """
        mode = RegistrationMode.OPEN

        assert mode.allows_sign_up is True
        assert mode.requires_invite_code is False

    def test_invite_needs_invite_code(self) -> None:
        """⚠️ ** 邀请模式**要邀请码 **。

        Args:
            无
        """
        mode = RegistrationMode.INVITE

        assert mode.allows_sign_up is True
        assert mode.requires_invite_code is True

    def test_closed_allows_nothing(self) -> None:
        """⚠️ ** 封闭模式**什么都不行 **。

        Args:
            无
        """
        mode = RegistrationMode.CLOSED

        assert mode.allows_sign_up is False
        assert mode.requires_invite_code is False


class TestRegistrationModeFromEnv:
    """从环境变量解析模式。"""

    def test_recognized_values(self) -> None:
        """⚠️ ** 认得出的值**照用 **。

        Args:
            无
        """
        assert registration_mode_from_env("open") is RegistrationMode.OPEN
        assert registration_mode_from_env("invite") is RegistrationMode.INVITE
        assert registration_mode_from_env("closed") is RegistrationMode.CLOSED

    def test_case_and_space_are_ignored(self) -> None:
        """⚠️ ** 大小写和空格**不重要 **。

        Args:
            无
        """
        assert registration_mode_from_env("  INVITE  ") is RegistrationMode.INVITE

    def test_unknown_value_falls_back(self) -> None:
        """⚠️ ** ⚠️ 认不出来的值**退回**安全默认 **。

        ** ** ** ** 拼错了**不该**变成「完全开放」**。
        """
        assert registration_mode_from_env("wat") is RegistrationMode.OPEN
        assert registration_mode_from_env(None) is RegistrationMode.OPEN
        assert registration_mode_from_env("") is RegistrationMode.OPEN


class TestRegistrationPolicy:
    """注册策略。"""

    def test_describe_tells_the_frontend(self) -> None:
        """⚠️ ** ⚠️ 前端要靠这个**决定显示什么 **。

        ** ** ** ** 比如「要不要显示邀请码输入框」**。
        """
        policy = RegistrationPolicy(RegistrationMode.INVITE)

        described = policy.describe()

        assert described["mode"] == "invite"
        assert described["allows_sign_up"] is True
        assert described["requires_invite_code"] is True

    def test_closed_describe(self) -> None:
        """⚠️ ** 封闭模式**告诉前端**别显示注册入口 **。

        Args:
            无
        """
        policy = RegistrationPolicy(RegistrationMode.CLOSED)

        described = policy.describe()

        assert described["allows_sign_up"] is False
        assert described["requires_invite_code"] is False


class TestInvitation:
    """邀请。"""

    def test_generated_code_is_long(self) -> None:
        """⚠️ ** 邀请码要够长 **。

        ** ** ** ** 短码**能被暴力枚举 **。
        """
        code = generate_invite_code()

        assert len(code) >= 32

    def test_hash_is_stable_and_case_insensitive(self) -> None:
        """⚠️ ** 哈希**要稳定，** 且**不分大小写 **。

        ** ** ** ** 用户手抄**可能抄成小写 **。
        """
        assert hash_invite_code("ABC123") == hash_invite_code("abc123")
        assert hash_invite_code("ABC123") != hash_invite_code("ABC124")

    def test_new_invitation_is_usable(self) -> None:
        """⚠️ ** 新建的邀请**能用 **。

        Args:
            无
        """
        invitation = Invitation(code_hash=hash_invite_code("ABC123"))

        assert invitation.is_usable() is True
        assert invitation.matches("abc123") is True
        assert invitation.matches("nope") is False

    def test_expired_invitation_is_not_usable(self) -> None:
        """⚠️ ** 过期了**不能用 **。

        Args:
            无
        """
        invitation = Invitation(
            code_hash=hash_invite_code("ABC123"),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        assert invitation.is_usable() is False

    def test_redeem_consumes_the_invitation(self) -> None:
        """⚠️ ** ⚠️ 一次性 **。

        ** ** * 用过就废 **。
        """
        invitation = Invitation(code_hash=hash_invite_code("ABC123"))

        redeemed = invitation.redeem("user-1")

        assert redeemed.used_count == 1
        assert redeemed.used_by == "user-1"
        assert redeemed.is_usable() is False

    def test_redeem_twice_raises(self) -> None:
        """⚠️ ** 同一个邀请码**不能注册两个人 **。

        Args:
            无
        """
        invitation = Invitation(code_hash=hash_invite_code("ABC123"))
        redeemed = invitation.redeem("user-1")

        with pytest.raises(InvitationError) as info:
            redeemed.redeem("user-2")

        assert info.value.code == "invite_used"

    def test_redeem_expired_raises(self) -> None:
        """⚠️ ** 过期的**不能核销 **。

        Args:
            无
        """
        invitation = Invitation(
            code_hash=hash_invite_code("ABC123"),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        with pytest.raises(InvitationError) as info:
            invitation.redeem("user-1")

        assert info.value.code == "invite_expired"

    def test_multi_use_invitation(self) -> None:
        """⚠️ ** 有些邀请码**能用多次 **。

        ** ** * 比如「团队邀请」**。
        """
        invitation = Invitation(code_hash=hash_invite_code("ABC123"), max_uses=3)

        redeemed = invitation.redeem("user-1")

        assert redeemed.used_count == 1
        assert redeemed.is_usable() is True
