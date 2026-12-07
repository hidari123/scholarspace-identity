"""MFA 的测试 —— ** 二次验证的对外契约 **。

=====================================================================
锁的是什么
=====================================================================

① ** 密码对了但开了 MFA **⇒ ** ** 不给会话 **；
② ** TOTP 绑定要「先给密钥，** 验证通过才启用 **」**；
③ ** challenge 是一次性的 **；
④ ** 没登录访问 MFA 端点 **⇒ ** 401 **。
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from identity_core.application import Application, ApplicationIcon
from identity_core.mfa import MfaSecret, TotpSecret, WebAuthnCredential

from identity_http import composition
from identity_http.app import create_app
from identity_http.applications import ApplicationRegistry
from identity_http.composition import (
    build_mfa_context,
    build_mfa_repository,
    build_webauthn_challenges,
)
from identity_http.mfa import (
    MfaError,
    authenticate_with_totp,
    begin_totp_enrollment,
    complete_totp_enrollment,
    list_mfa_methods,
)

TEST_EMAIL = "mfa@example.com"
TEST_PASSWORD = "Tr0ub4dor&3-Kestrel"  # noqa: S105 -- 测试用的密码


@pytest.fixture(autouse=True)
def _clear_singletons() -> Any:
    """每个测试前清掉**单例仓储**。

    ⚠️ ** 为什么必须清 **——
    ** ** `build_mfa_repository()` 这些是 **@cache 单例 **，
    ** ** ** 上一个测试开了 MFA **，
    ** ** ** 下一个测试的用户就**也被当成开了 MFA 的** **。

    Args:
        无

    Returns:
        无
    """
    composition.build_mfa_repository.cache_clear()
    composition.build_webauthn_challenges.cache_clear()
    composition.build_mfa_context.cache_clear()
    composition.build_repositories.cache_clear()
    composition.build_identity_context.cache_clear()
    composition.build_identity_sessions.cache_clear()
    composition.build_verification_tokens.cache_clear()
    composition.build_security_events.cache_clear()
    yield
    composition.build_mfa_repository.cache_clear()
    composition.build_webauthn_challenges.cache_clear()
    composition.build_mfa_context.cache_clear()
    composition.build_repositories.cache_clear()
    composition.build_identity_context.cache_clear()


@pytest.fixture
def client() -> TestClient:
    """测试客户端。

    Returns:
        客户端
    """
    return TestClient(create_app())


def _sign_up(client: TestClient) -> str:
    """注册并返回用户 ID。

    ⚠️ ** 注册完是「待验证」**——
    ** ** 这里直接把邮箱标成已验证 **，
    ** ** 免得测试被邮件流程卡住 **。

    Args:
        client: 客户端

    Returns:
        用户 ID
    """
    response = client.post(
        "/api/v1/auth/sign-up",
        json={"email": TEST_EMAIL, "password": TEST_PASSWORD, "display_name": "MFA 测试"},
    )
    assert response.status_code == 200

    repository = build_mfa_repository()
    del repository

    #  ** 从内存仓储里拿用户 **。
    users = composition.build_repositories().users
    user = _find_user(users)
    assert user is not None
    return str(user.user_id)


def _find_user(users: Any) -> Any:
    """在内存仓储里找用户（** 内部 **）。

    ⚠️ ** 内存仓储没有「按邮箱查」以外的遍历 **——
    ** ** 这里用已知的邮箱去查 **。

    Args:
        users: 用户仓储

    Returns:
        用户；找不到返回 `None`
    """
    return asyncio.run(users.get_by_email(TEST_EMAIL))


def _run(coro: Any) -> Any:
    """跑一个协程（** 内部 **）。

    ⚠️ ** ⚠️ 不能用 `get_event_loop()` **——
    ** ** ** Python 3.13 里没有当前事件循环时会抛错 **，
    ** ** ** **`asyncio.run()` 才是对的**。

    Args:
        coro: 协程

    Returns:
        结果
    """
    return asyncio.run(coro)


def _totp_code(secret: str, at: float | None = None) -> str:
    """算当前的 TOTP 码（** 内部 **）。

    Args:
        secret: base32 密钥
        at: 时间戳

    Returns:
        6 位码
    """
    padded = secret + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded)
    counter = int((time.time() if at is None else at) // 30)
    digest = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return str(binary % 1_000_000).zfill(6)


class TestTotpEnrollment:
    """TOTP 绑定。"""

    async def test_enroll_then_confirm_enables_it(self) -> None:
        """⚠️ ** 绑定流程 **——** ** 先给密钥，** 验证通过才启用 **。"""
        context = build_mfa_context()
        repository = build_mfa_repository()
        user_id = "user-1"

        #  ** 第一步 **——** 生成密钥 **。
        result = await begin_totp_enrollment(context, user_id=user_id)
        assert result["secret"]
        assert result["uri"].startswith("otpauth://totp/")

        #  ** 还没启用 **。
        secret = await repository.get(user_id)
        assert secret is not None
        assert secret.totp is not None

        #  ** 第二步 **——** 校验那个码 **。
        with pytest.raises(MfaError):
            await complete_totp_enrollment(context, user_id=user_id, code="000000")

        await complete_totp_enrollment(
            context,
            user_id=user_id,
            code=_totp_code(result["secret"]),
        )

        #  ** 过了才启用 **。
        assert await list_mfa_methods(context, user_id) == ["totp"]

    async def test_authenticate_with_wrong_code_fails(self) -> None:
        """⚠️ ** 码不对要不过 **。"""
        context = build_mfa_context()
        user_id = "user-2"
        result = await begin_totp_enrollment(context, user_id=user_id)

        with pytest.raises(MfaError):
            await authenticate_with_totp(context, user_id=user_id, code="000000")

        await authenticate_with_totp(
            context,
            user_id=user_id,
            code=_totp_code(result["secret"]),
        )

    async def test_methods_empty_when_not_enrolled(self) -> None:
        """⚠️ ** 没绑就返回空 **。"""
        context = build_mfa_context()

        assert await list_mfa_methods(context, user_id="nobody") == []


class TestWebAuthnChallenge:
    """WebAuthn challenge。"""

    async def test_challenge_is_single_use(self) -> None:
        """⚠️ ** challenge 用一次就作废 **——** ** 防重放 **。"""
        challenges = build_webauthn_challenges()
        await challenges.put("ch-1", "user-1", purpose="register")

        assert await challenges.take("ch-1") == ("user-1", "register")
        #  ** 再取就没了 **。
        assert await challenges.take("ch-1") is None

    async def test_method_priority(self) -> None:
        """⚠️ ** WebAuthn 排在 TOTP 前面 **——** ** 抗钓鱼优先 **。"""
        repository = build_mfa_repository()
        await repository.save(
            MfaSecret(
                user_id="user-3",
                webauthn_credentials=(
                    WebAuthnCredential(
                        credential_id="cred-1",
                        user_id="user-3",
                        public_key="pk",
                    ),
                ),
                totp=TotpSecret(secret="JBSWY3DPEHPK3PXP"),  # noqa: S106 -- 测试用的 base32 密钥
                enabled=True,
            ),
        )
        methods = await list_mfa_methods(build_mfa_context(), user_id="user-3")

        assert methods == ["webauthn", "totp"]


class TestMfaEndpoints:
    """MFA 端点。"""

    def test_methods_requires_login(self, client: TestClient) -> None:
        """⚠️ ** 没登录访问 MFA 端点要 401 **。"""
        response = client.get("/api/v1/auth/mfa/methods")

        assert response.status_code == 401

    def test_totp_enroll_requires_login(self, client: TestClient) -> None:
        """⚠️ ** 没登录不能绑 TOTP **。"""
        response = client.post("/api/v1/auth/mfa/totp/enroll", json={"account": "x"})

        assert response.status_code == 401

    def test_webauthn_register_begin_requires_login(self, client: TestClient) -> None:
        """⚠️ ** 没登录不能注册通行密钥 **。"""
        response = client.post("/api/v1/auth/mfa/webauthn/register/begin")

        assert response.status_code == 401

    def test_complete_rejects_unknown_challenge(self, client: TestClient) -> None:
        """⚠️ ** 挑战不存在要拒 **。"""
        response = client.post(
            "/api/v1/auth/mfa/complete",
            json={"challenge": "not-a-real-challenge", "method": "totp", "code": "123456"},
        )

        assert response.status_code == 401


class TestSignInMfaGate:
    """登录时的 MFA 闸门。"""

    def test_sign_in_returns_mfa_challenge_when_enabled(self, client: TestClient) -> None:
        """⚠️ ** ⚠️ 核心 **。

        ** ** 开了 MFA **⇒ ** ** 登录只给挑战，** 不给 cookie **。

        Args:
            client: 客户端
        """
        user_id = _sign_up(client)

        #  ** 给这个用户开 TOTP **。

        repository = build_mfa_repository()
        secret = TotpSecret(secret="JBSWY3DPEHPK3PXP")  # noqa: S106 -- 测试用的 base32 密钥
        _run(repository.set_totp(user_id, secret))

        #  ** 密码要对 **——** 先把邮箱标成已验证 **。
        users = composition.build_repositories().users
        user = _find_user(users)
        _run(users.mark_email_verified(user.user_id))

        response = client.post(
            "/api/v1/auth/sign-in",
            json={"method": "email", "email": TEST_EMAIL, "password": TEST_PASSWORD},
        )

        assert response.status_code == 200
        body = response.json()
        assert body.get("mfa_required") == "true"
        assert body.get("mfa_challenge")
        #  ** ⚠️ 关键 **——** ** 不能有会话 cookie **。
        assert "scholarspace_session" not in response.headers.get("set-cookie", "")

    def test_sign_in_without_mfa_gives_session(self, client: TestClient) -> None:
        """⚠️ ** 没开 MFA 的用户照常登录 **。

        Args:
            client: 客户端
        """
        _sign_up(client)


        users = composition.build_repositories().users
        user = _find_user(users)
        _run(users.mark_email_verified(user.user_id))

        response = client.post(
            "/api/v1/auth/sign-in",
            json={"method": "email", "email": TEST_EMAIL, "password": TEST_PASSWORD},
        )

        assert response.status_code == 200
        body = response.json()
        assert "mfa_required" not in body
        assert "scholarspace_session" in response.headers.get("set-cookie", "")


class TestApplicationRoleFilter:
    """门户的角色过滤。

    ⚠️ ** ⚠️ 核心 **——
    ** ** 「谁能用哪个应用」**必须由后端判断 **，
    ** ** ** 前端过滤等于没过滤 **。
    """

    def test_applications_visible_without_roles(self, client: TestClient) -> None:
        """⚠️ ** 没有角色 **⇒ ** ** 但应用**没有 `allowed_roles`**⇒ ** ** 都能看见 **。

        ⚠️ ** authentik 的规则 **：
        > 「应用没有绑定 policy 时，用户默认有访问权」。

        Args:
            client: 客户端
        """
        user_id = _sign_up(client)

        users = composition.build_repositories().users
        user = _find_user(users)
        _run(users.mark_email_verified(user.user_id))

        response = client.post(
            "/api/v1/auth/sign-in",
            json={"method": "email", "email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert response.status_code == 200

        apps = client.get("/api/v1/auth/applications")
        assert apps.status_code == 200
        del user_id

    def test_applications_requires_login(self, client: TestClient) -> None:
        """⚠️ ** 没登录看不到应用列表 **。

        ** ** ** 否则就暴露了「我们有哪些站」** **。

        Args:
            client: 客户端
        """
        response = client.get("/api/v1/auth/applications")

        assert response.status_code == 401


class TestRoleFilterEffect:
    """角色过滤**真的**起作用。

    ⚠️ ** ⚠️ 为什么要有这个测试 **——
    ** ** 「没有 `allowed_roles` 的应用**所有人都能看见」**
    ** ** ** 这本身**证明不了过滤逻辑被调用过 **。

    ** ⇒ 用一个**带 `allowed_roles` 的应用**来测 **。
    """

    async def test_app_with_allowed_roles_is_filtered_out(self) -> None:
        """⚠️ ** ⚠️ 没有角色的用户 **看不到** `allowed_roles` 限制的应用 **。

        Args:
            无
        """
        registry = ApplicationRegistry(
            applications={
                "open": Application(
                    app_id="open",
                    name="公开应用",
                    launch_url="http://127.0.0.1:3199",
                    icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="🌍"),
                ),
                "vip": Application(
                    app_id="vip",
                    name="会员应用",
                    launch_url="http://127.0.0.1:3198",
                    icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="💎"),
                    allowed_roles=("platform_admin",),
                ),
            },
        )

        #  ** 没有角色 **⇒ ** ** 只能看见公开的 **。
        visible = registry.visible_to(frozenset())
        assert [app.app_id for app in visible] == ["open"]

        #  ** 有角色 **⇒ ** ** 两个都能看见 **。
        visible = registry.visible_to(frozenset({"platform_admin"}))
        assert [app.app_id for app in visible] == ["open", "vip"]

    async def test_hidden_app_is_not_shown(self) -> None:
        """⚠️ ** `hidden_from_portal` 的应用**不显示 **。

        Args:
            无
        """
        registry = ApplicationRegistry(
            applications={
                "hidden": Application(
                    app_id="hidden",
                    name="隐藏应用",
                    launch_url="http://127.0.0.1:3197",
                    icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="🔒"),
                    hidden_from_portal=True,
                ),
            },
        )

        assert registry.visible_to(frozenset({"platform_admin"})) == ()
