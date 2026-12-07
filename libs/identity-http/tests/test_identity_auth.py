"""身份侧认证的测试 —— ** 迁移过来的能力 **。

⚠️ 这些测试**从组装仓迁过来**，
** 但适配到了 `identity_core` 的模型上**（** UUID + `EmailAddress` **）。

⚠️ **这些测试锁的是「对外契约」**——
    · ** 注册不泄露「邮箱是否已注册」**；
    · ** 邮箱没验证不给登录**；
    · ** 限流 + 指数退避**；
    · ** 验证链接一次性**。
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from identity_http.app import create_app
from identity_http.composition import (
    build_identity_sessions,
    build_repositories,
    build_security_events,
    build_verification_tokens,
)
from identity_http.rate_limit import RateLimiter
from identity_http.routers import identity_auth
from identity_http.use_cases import IdentityContext

__all__ = ["TestIdentityAuth"]


class RecordingEmailSender:
    """把发出去的邮件记下来 —— 测试用。"""

    def __init__(self) -> None:
        """建一个空的记录器。"""
        self.sent: list[tuple[str, str, str]] = []

    async def send(self, to: str, subject: str, body: str) -> bool:
        """记一封邮件。

        Args:
            to: 收件人
            subject: 标题
            body: 正文

        Returns:
            永远返回 `True`
        """
        self.sent.append((to, subject, body))
        return True

    def latest_token(self, marker: str = "email-verify") -> str:
        """从最后一封邮件里抽 token。

        Args:
            marker: 链接里的路径片段

        Returns:
            明文 token
        """
        for _to, _subject, body in reversed(self.sent):
            if f"/{marker}?token=" in body:
                return body.split(f"/{marker}?token=", 1)[1].split("\n", 1)[0].strip()
        raise AssertionError(f"没有找到 {marker} 的验证链接")


@pytest.fixture
def email_sender() -> RecordingEmailSender:
    """建一个记录邮件的 sender。

    Returns:
        邮件记录器
    """
    return RecordingEmailSender()


@pytest.fixture
def limiter() -> RateLimiter:
    """建一个限流器 —— ** 整个测试共用一个 **（** 要记状态的 **）。

    Returns:
        限流器
    """
    return RateLimiter(threshold=3, base_delay=1, max_delay=30)


@pytest.fixture
def client(email_sender: RecordingEmailSender, limiter: RateLimiter) -> TestClient:
    """建一个测试客户端 —— 依赖被覆盖。

    Args:
        email_sender: 邮件记录器
        limiter: 限流器

    Returns:
        测试客户端
    """
    app = create_app()

    def _context() -> IdentityContext:
        return IdentityContext(
            users=build_repositories().users,
            credentials=build_repositories().credentials,
            sessions=build_identity_sessions(),
            tokens=build_verification_tokens(),
            email=email_sender,
            events=build_security_events(),
        )

    app.dependency_overrides[identity_auth.get_identity_context] = _context
    app.dependency_overrides[identity_auth.get_rate_limiter] = lambda: limiter
    return TestClient(app)


def _signup(client: TestClient, email: str = "a@example.com") -> None:
    """走一遍注册。

    Args:
        client: 测试客户端
        email: 邮箱
    """
    client.post(
        "/api/v1/auth/sign-up",
        json={
            "method": "email",
            "email": email,
            "password": "Tr0ub4dor&3-Kestrel",
            "display_name": "测试",
        },
    )


class TestIdentityAuth:
    """身份侧认证。"""

    # ══════════════════════════════════════════════════════
    # ⚠️ A1 消除账号枚举
    # ══════════════════════════════════════════════════════

    def test_sign_up_does_not_create_session(self, client: TestClient) -> None:
        """⚠️ **注册不建会话** —— ** 这是消除账号枚举的关键 **。"""
        response = client.post(
            "/api/v1/auth/sign-up",
            json={
                "method": "email",
                "email": "a@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
                "display_name": "测试",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert "token" not in body
        assert "user_id" not in body
        assert body["message_key"] == "identity.state.checkEmail"
        assert "scholarspace_session" not in response.headers.get("set-cookie", "")

    def test_duplicate_email_is_indistinguishable(self, client: TestClient) -> None:
        """⚠️ **重复邮箱和新邮箱的响应必须一模一样**。"""
        payload = {
            "method": "email",
            "email": "dup@example.com",
            "password": "Tr0ub4dor&3-Kestrel",
        }

        first = client.post("/api/v1/auth/sign-up", json=payload)
        second = client.post("/api/v1/auth/sign-up", json=payload)

        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
        assert "scholarspace_session" not in first.headers.get("set-cookie", "")
        assert "scholarspace_session" not in second.headers.get("set-cookie", "")
        assert "email_taken" not in second.text

    # ══════════════════════════════════════════════════════
    # ⚠️ A1 邮箱验证
    # ══════════════════════════════════════════════════════

    def test_verify_email_creates_session(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
    ) -> None:
        """⚠️ **验证通过才建会话**。"""
        _signup(client, "verify@example.com")

        token = email_sender.latest_token()
        response = client.get(f"/api/v1/auth/email-verify?token={token}", follow_redirects=False)

        assert response.status_code == 303
        assert "scholarspace_session" in response.headers.get("set-cookie", "")

    def test_verify_token_is_single_use(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
    ) -> None:
        """⚠️ **同一个 token 只能用一次**。"""
        _signup(client, "once@example.com")

        token = email_sender.latest_token()
        assert (
            client.get(
                f"/api/v1/auth/email-verify?token={token}",
                follow_redirects=False,
            ).status_code
            == 303
        )
        assert (
            client.get(
                f"/api/v1/auth/email-verify?token={token}",
                follow_redirects=False,
            ).status_code
            == 400
        )

    def test_verify_invalid_token(self, client: TestClient) -> None:
        """⚠️ ** 无效 token 要拒 **。"""
        response = client.get("/api/v1/auth/email-verify?token=garbage")
        assert response.status_code == 400
        assert response.json()["code"] == "identity.invalid_verification_token"

    def test_sign_in_blocked_until_verified(
        self,
        client: TestClient,
    ) -> None:
        """⚠️ **邮箱没验证不能登录** —— ** 返回 `email_not_verified` **。

        ** ⇒ 这**不**构成枚举 —— ** 要走到这一步得先有正确密码 **。
        """
        _signup(client, "unverified@example.com")

        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "unverified@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        assert response.status_code == 403
        assert response.json()["code"] == "identity.email_not_verified"

    def test_sign_in_after_verification(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
    ) -> None:
        """⚠️ **验证之后就能登录了**。"""
        _signup(client, "ok@example.com")

        token = email_sender.latest_token()
        client.get(f"/api/v1/auth/email-verify?token={token}")

        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "ok@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        assert response.status_code == 200
        assert "scholarspace_session" in response.headers.get("set-cookie", "")

    # ══════════════════════════════════════════════════════
    # ⚠️ A2 限流
    # ══════════════════════════════════════════════════════

    def test_rate_limit_after_failures(self, client: TestClient) -> None:
        """⚠️ **连续失败到阈值就限流**。"""
        for _ in range(3):
            client.post(
                "/api/v1/auth/sign-in",
                json={
                    "method": "email",
                    "email": "brute@example.com",
                    "password": "wrong-password-123",
                },
            )

        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "brute@example.com",
                "password": "wrong-password-123",
            },
        )

        assert response.status_code == 429
        assert response.json()["code"] == "identity.rate_limited"
        assert response.headers.get("retry-after")

    def test_wrong_password_gives_invalid_credentials(self, client: TestClient) -> None:
        """⚠️ **密码错 → `invalid_credentials`**。"""
        _signup(client, "wrong@example.com")

        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "wrong@example.com",
                "password": "wrong-password-123",
            },
        )

        assert response.status_code == 401
        assert response.json()["code"] == "identity.invalid_credentials"

    def test_unknown_account_gives_same_code(self, client: TestClient) -> None:
        """⚠️ **账号不存在和密码错，错误码一样**。"""
        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "nobody@example.com",
                "password": "wrong-password-123",
            },
        )

        assert response.status_code == 401
        assert response.json()["code"] == "identity.invalid_credentials"

    # ══════════════════════════════════════════════════════
    # ⚠️ 会话
    # ══════════════════════════════════════════════════════

    def test_me_requires_login(self, client: TestClient) -> None:
        """⚠️ **没登录要 401**。"""
        response = client.get("/api/v1/auth/session/me")
        assert response.status_code == 401

    def test_me_returns_user(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
    ) -> None:
        """⚠️ **登录后能查到自己是誰**。"""
        _signup(client, "me@example.com")
        token = email_sender.latest_token()
        client.get(f"/api/v1/auth/email-verify?token={token}")
        client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "me@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        response = client.get("/api/v1/auth/session/me")

        assert response.status_code == 200
        body = response.json()
        assert body["email"] == "me@example.com"
        assert body["email_verified"] == "true"

    def test_sign_out_clears_session(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
    ) -> None:
        """⚠️ **退出之后 cookie 就失效了**。"""
        _signup(client, "out@example.com")
        token = email_sender.latest_token()
        client.get(f"/api/v1/auth/email-verify?token={token}")
        client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "out@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        assert client.get("/api/v1/auth/session/me").status_code == 200

        client.post("/api/v1/auth/sign-out")

        assert client.get("/api/v1/auth/session/me").status_code == 401

    # ══════════════════════════════════════════════════════
    # ⚠️ B5 应用门户
    # ══════════════════════════════════════════════════════

    def test_applications_requires_login(self, client: TestClient) -> None:
        """⚠️ **没登录不能看应用列表** —— ** 否则暴露了「我们有哪些站」**。"""
        response = client.get("/api/v1/auth/applications")
        assert response.status_code == 401

    def test_applications_returns_list(
        self,
        client: TestClient,
        email_sender: RecordingEmailSender,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """⚠️ **登录后能看到应用列表**。

        Args:
            client: 测试客户端
            email_sender: 邮件记录器
            monkeypatch: 环境变量补丁
        """
        monkeypatch.setenv("SCHOLARSPACE_APP_PAPER_URL", "http://127.0.0.1:3113")

        _signup(client, "portal@example.com")
        token = email_sender.latest_token()
        client.get(f"/api/v1/auth/email-verify?token={token}")
        client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "portal@example.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        response = client.get("/api/v1/auth/applications")

        assert response.status_code == 200
        apps = response.json()
        assert any(app["app_id"] == "paper" for app in apps)
        #  ⚠️ 不含任何密钥。
        assert "client_secret" not in response.text

    # ══════════════════════════════════════════════════════
    # ⚠️ A3 安全响应头
    # ══════════════════════════════════════════════════════

    def test_security_headers(self, client: TestClient) -> None:
        """⚠️ **安全响应头要在**。"""
        response = client.get("/api/v1/auth/session/me")

        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["x-content-type-options"] == "nosniff"
