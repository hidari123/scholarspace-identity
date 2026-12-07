"""注册模式的 HTTP 层测试。

**这些测试锁的是「接口层也成立」**——
    · ** `/registration` **告诉前端**现在是什么模式 **；
    · ** 邀请模式 **⇒ ** ** 没码 **⇒ ** ** 400 **；
    · ** 封闭模式 **⇒ ** ** 403 **。
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from identity_core.invitation import Invitation, generate_invite_code, hash_invite_code
from identity_core.registration import RegistrationMode, RegistrationPolicy

from identity_http.app import create_app
from identity_http.composition import build_invitation_repository
from identity_http.registration import (
    RegistrationContext,
    check_registration,
    redeem_invitation,
)
from identity_http.storage.invitation_memory import InMemoryInvitationRepository

TEST_EMAIL = "reg@test.com"
TEST_PASSWORD = "Tr0ub4dor&3-Kestrel"  # noqa: S105 -- 测试密码，不是真的密钥


@pytest.fixture(autouse=True)
def _reset_registration_mode() -> Any:
    """每个测试前后都把注册模式恢复成「开放」。

    ⚠️ ** 不然**一个测试改了环境变量 **，
    ** ** ** ** 后面**全部**跟着变 **。

    Yields:
        无
    """
    previous = os.environ.get("REGISTRATION_MODE")
    os.environ.pop("REGISTRATION_MODE", None)
    yield
    if previous is None:
        os.environ.pop("REGISTRATION_MODE", None)
    else:
        os.environ["REGISTRATION_MODE"] = previous


class TestCheckRegistration:
    """注册判断。"""

    async def test_open_allows_everything(self) -> None:
        """⚠️ ** 开放模式**不看邀请码 **。

        Args:
            无
        """
        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.OPEN),
            invitations=InMemoryInvitationRepository(),
        )

        decision = await check_registration(context)

        assert decision.allowed is True

    async def test_closed_rejects_everything(self) -> None:
        """⚠️ ** 封闭模式**什么都不行 **。

        ⚠️ ** 就算**邀请码是对的**也不行 **——
        ** ** ** ** 「完全关闭」**优先 **。

        Args:
            无
        """
        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.CLOSED),
            invitations=InMemoryInvitationRepository(),
        )

        decision = await check_registration(context, invite_code="WHATEVER")

        assert decision.allowed is False
        assert decision.code == "registration_closed"
        assert decision.status_code == 403

    async def test_invite_without_code_is_rejected(self) -> None:
        """⚠️ ** 邀请模式**没码不行 **。

        Args:
            无
        """
        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.INVITE),
            invitations=InMemoryInvitationRepository(),
        )

        decision = await check_registration(context)

        assert decision.allowed is False
        assert decision.code == "invite_code_required"

    async def test_invite_with_wrong_code_is_rejected(self) -> None:
        """⚠️ ** 错码不行 **。

        Args:
            无
        """
        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.INVITE),
            invitations=InMemoryInvitationRepository(),
        )

        decision = await check_registration(context, invite_code="WRONG")

        assert decision.allowed is False
        assert decision.code == "invite_code_invalid"

    async def test_invite_with_valid_code_is_allowed(self) -> None:
        """⚠️ ** 对的码**放行 **。

        Args:
            无
        """
        code = generate_invite_code()
        repository = InMemoryInvitationRepository()
        await repository.create(
            Invitation(code_hash=hash_invite_code(code), invited_by="admin-1"),
        )

        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.INVITE),
            invitations=repository,
        )

        decision = await check_registration(context, invite_code=code)

        assert decision.allowed is True

    async def test_expired_invite_is_rejected(self) -> None:
        """⚠️ ** 过期的邀请码**不行 **。

        Args:
            无
        """
        code = generate_invite_code()
        repository = InMemoryInvitationRepository()
        await repository.create(
            Invitation(
                code_hash=hash_invite_code(code),
                expires_at=datetime.now(UTC) - timedelta(minutes=1),
            ),
        )

        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.INVITE),
            invitations=repository,
        )

        decision = await check_registration(context, invite_code=code)

        assert decision.allowed is False
        assert decision.code == "invite_expired"

    async def test_redeem_records_who_used_it(self) -> None:
        """⚠️ ** 核销**要记下「**是谁**用掉的」**。

        Args:
            无
        """
        code = generate_invite_code()
        repository = InMemoryInvitationRepository()
        await repository.create(
            Invitation(code_hash=hash_invite_code(code), invited_by="admin-1"),
        )

        context = RegistrationContext(
            policy=RegistrationPolicy(RegistrationMode.INVITE),
            invitations=repository,
        )

        redeemed = await redeem_invitation(
            context,
            invite_code=code,
            user_id="user-1",
        )

        assert redeemed.used_by == "user-1"
        assert redeemed.used_count == 1


class TestRegistrationEndpoints:
    """注册接口。"""

    def test_registration_mode_endpoint_reports_open(self) -> None:
        """⚠️ ** `/registration` **告诉前端**现在是什么模式 **。

        Args:
            无
        """
        client = TestClient(create_app())

        response = client.get("/api/v1/auth/registration")

        assert response.status_code == 200
        body = response.json()
        assert body["mode"] == "open"
        assert body["allows_sign_up"] is True
        assert body["requires_invite_code"] is False

    def test_sign_up_works_in_open_mode(self) -> None:
        """⚠️ ** 开放模式**能正常注册 **。

        Args:
            无
        """
        client = TestClient(create_app())

        response = client.post(
            "/api/v1/auth/sign-up",
            json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD,
                "display_name": "注册测试",
            },
        )

        assert response.status_code == 200

    def test_sign_up_needs_invite_code_in_invite_mode(self) -> None:
        """⚠️ ** 邀请模式**没码**不能注册 **。

        Args:
            无
        """
        os.environ["REGISTRATION_MODE"] = "invite"
        client = TestClient(create_app())

        response = client.post(
            "/api/v1/auth/sign-up",
            json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD,
                "display_name": "注册测试",
            },
        )

        assert response.status_code == 400
        assert response.json()["code"] == "invite_code_required"

    def test_sign_up_rejected_in_closed_mode(self) -> None:
        """⚠️ ** 封闭模式**一律拒绝 **。

        Args:
            无
        """
        os.environ["REGISTRATION_MODE"] = "closed"
        client = TestClient(create_app())

        response = client.post(
            "/api/v1/auth/sign-up",
            json={
                "email": TEST_EMAIL,
                "password": TEST_PASSWORD,
                "display_name": "注册测试",
            },
        )

        assert response.status_code == 403
        assert response.json()["code"] == "registration_closed"


class TestInvitationRepository:
    """邀请仓储。"""

    def test_composition_builds_one(self) -> None:
        """⚠️ ** composition **能造出仓储 **。

        Args:
            无
        """
        repository = build_invitation_repository()

        assert isinstance(repository, InMemoryInvitationRepository)
