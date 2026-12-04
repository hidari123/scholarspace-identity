"""跨站会话的测试 —— **「一次登录，全站通行」的站这侧**。

**这些测试锁的是「对外契约」**——
    · 落库的是**哈希**，** 不是明文 **；
    · cookie 属性（** HttpOnly / SameSite / Path **，** 不设 domain **）；
    · 过期会话**不算有效**；
    · 没登录返回 **401**，** 不是 200 + null **。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient

from identity_http import create_app
from identity_http.cross_site_session import (
    SESSION_COOKIE_NAME,
    build_session_cookie,
    create_site_session,
    format_set_cookie,
    hash_session_token,
    resolve_site_session,
    revoke_user_sessions,
)
from identity_http.routers import cross_site
from identity_http.storage.in_memory import InMemorySessionRepository


async def await_create(
    repository: InMemorySessionRepository,
    user_id: str,
) -> tuple[object, str]:
    """建一个会话（** 测试辅助 **）。

    Args:
        repository: 会话仓储
        user_id: 用户 id

    Returns:
        (会话记录, 明文 token)
    """
    return await create_site_session(repository, user_id)


async def await_find(
    repository: InMemorySessionRepository,
    token: str,
) -> object | None:
    """按 token 找会话（** 测试辅助 **）。

    Args:
        repository: 会话仓储
        token: 明文 token

    Returns:
        会话；没有返回 None
    """
    return await resolve_site_session(repository, token)


@pytest.fixture
def repository() -> InMemorySessionRepository:
    """每个测试一套独立的会话仓储。

    Returns:
        会话仓储
    """
    return InMemorySessionRepository()


@pytest.fixture
def client(repository: InMemorySessionRepository) -> TestClient:
    """带依赖覆盖的测试客户端。

    Args:
        repository: 会话仓储

    Returns:
        测试客户端
    """
    app = create_app()
    app.dependency_overrides[cross_site.get_session_repository] = lambda: repository
    return TestClient(app)


# ══════════════════════════════════════════════════════════
# 会话
# ══════════════════════════════════════════════════════════


class TestSiteSession:
    """站本地会话。"""

    @pytest.mark.asyncio
    async def test_stores_hash_not_plaintext(self, repository: InMemorySessionRepository) -> None:
        """⚠️ **落库的是哈希** —— 不是明文。

        Args:
            repository: 会话仓储
        """
        record, token = await create_site_session(repository, "user-1")

        assert record.token_hash != token
        assert record.token_hash == hash_session_token(token)

    @pytest.mark.asyncio
    async def test_token_resolves_to_session(self, repository: InMemorySessionRepository) -> None:
        """用 token 能找回会话。

        Args:
            repository: 会话仓储
        """
        _record, token = await create_site_session(repository, "user-1")

        found = await resolve_site_session(repository, token)
        assert found is not None
        assert found.user_id == "user-1"

    @pytest.mark.asyncio
    async def test_wrong_token_resolves_to_none(
        self,
        repository: InMemorySessionRepository,
    ) -> None:
        """错的 token 找不到。

        Args:
            repository: 会话仓储
        """
        await create_site_session(repository, "user-1")

        assert await resolve_site_session(repository, "wrong") is None
        assert await resolve_site_session(repository, None) is None

    @pytest.mark.asyncio
    async def test_expired_session_is_invalid(self, repository: InMemorySessionRepository) -> None:
        """过期会话**不算有效**。

        Args:
            repository: 会话仓储
        """
        record, token = await create_site_session(repository, "user-1", ttl_seconds=-1)

        assert record.is_expired() is True
        assert await resolve_site_session(repository, token) is None

    @pytest.mark.asyncio
    async def test_revoke_all_sessions_for_user(
        self,
        repository: InMemorySessionRepository,
    ) -> None:
        """「退出所有设备」—— 删掉该用户的全部会话。

        Args:
            repository: 会话仓储
        """
        _r1, token1 = await create_site_session(repository, "user-1")
        _r2, token2 = await create_site_session(repository, "user-1")
        _r3, token3 = await create_site_session(repository, "user-2")

        assert await revoke_user_sessions(repository, "user-1") == 2

        assert await resolve_site_session(repository, token1) is None
        assert await resolve_site_session(repository, token2) is None
        #  ** 别的用户不受影响 **。
        assert await resolve_site_session(repository, token3) is not None


# ══════════════════════════════════════════════════════════
# Cookie
# ══════════════════════════════════════════════════════════


class TestSessionCookie:
    """会话 cookie。"""

    def test_has_httponly_and_samesite(self) -> None:
        """cookie 带 HttpOnly + SameSite=Lax + Path=/。"""
        cookie = build_session_cookie("token-value")
        header = format_set_cookie(cookie)

        assert "HttpOnly" in header
        assert "SameSite=Lax" in header
        assert "Path=/" in header

    def test_no_domain_attribute(self) -> None:
        """⚠️ **不设 domain** —— 设了就是「共享 cookie 域」。"""
        header = format_set_cookie(build_session_cookie("token-value"))
        assert "Domain=" not in header

    def test_secure_only_in_production(self) -> None:
        """Secure 只在生产环境加。"""
        assert "Secure" not in format_set_cookie(build_session_cookie("t"))
        assert "Secure" in format_set_cookie(build_session_cookie("t", secure=True))

    def test_max_age_zero_means_delete(self) -> None:
        """max_age=0 是「删 cookie」。"""
        header = format_set_cookie(build_session_cookie("", max_age=0))
        assert "Max-Age=0" in header


# ══════════════════════════════════════════════════════════
# HTTP 端点
# ══════════════════════════════════════════════════════════


class TestCrossSiteEndpoints:
    """跨站会话的 HTTP 端点。"""

    def test_callback_sets_cookie(self, client: TestClient) -> None:
        """回调后要下发 cookie。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/identity/session/callback",
            json={
                "user_id": "user-1",
                "display_name": "张三",
                "email": "zhang@example.com",
                "roles": ["member"],
            },
        )

        assert response.status_code == 200
        assert response.json()["user_id"] == "user-1"

        set_cookie = response.headers.get("set-cookie", "")
        assert SESSION_COOKIE_NAME in set_cookie
        assert "HttpOnly" in set_cookie

    def test_me_returns_401_without_cookie(self, client: TestClient) -> None:
        """没登录返回 401 —— 不是 200 + null。

        Args:
            client: 测试客户端
        """
        response = client.get("/api/identity/session/me")
        assert response.status_code == 401

    def test_me_returns_user_with_cookie(self, client: TestClient) -> None:
        """带 cookie 能读到当前用户。

        Args:
            client: 测试客户端
        """
        client.post(
            "/api/identity/session/callback",
            json={"user_id": "user-1", "display_name": "张三"},
        )

        response = client.get("/api/identity/session/me")
        assert response.status_code == 200
        assert response.json()["user_id"] == "user-1"

    def test_logout_clears_cookie(self, client: TestClient) -> None:
        """退出登录要清 cookie。

        Args:
            client: 测试客户端
        """
        client.post("/api/identity/session/callback", json={"user_id": "user-1"})

        response = client.post("/api/identity/session/logout")
        assert response.status_code == 204
        assert "Max-Age=0" in response.headers.get("set-cookie", "")

    def test_callback_rejects_missing_user_id(self, client: TestClient) -> None:
        """缺 user_id 要被拒。

        Args:
            client: 测试客户端
        """
        response = client.post("/api/identity/session/callback", json={"user_id": ""})
        assert response.status_code == 400

    def test_expired_cookie_is_rejected(
        self,
        client: TestClient,
        repository: InMemorySessionRepository,
    ) -> None:
        """过期 cookie 要被拒。

        Args:
            client: 测试客户端
            repository: 会话仓储
        """
        client.post("/api/identity/session/callback", json={"user_id": "user-1"})

        #  ** 把所有会话都改成过期 **。
        now = time.time()
        for record in repository._sessions.values():
            object.__setattr__(record, "expires_at", now - 10)

        response = client.get("/api/identity/session/me")
        assert response.status_code == 401


class TestRevokeEndpoint:
    """⚠️ **接收「退出所有设备」通知**。

    ** 这是 identity 通知各站的回调地址 **——
    ** ** 用户点「退出所有设备」时，** identity 会 POST 到这儿 **。
    """

    @pytest.mark.asyncio
    async def test_revoke_removes_user_sessions(
        self,
        client: TestClient,
        repository: InMemorySessionRepository,
    ) -> None:
        """⚠️ **通知来了，** 该用户的会话要全作废 **。

        Args:
            client: 测试客户端
            repository: 会话仓储
        """
        #  ** 先建两个会话 **。
        _r1, token1 = await await_create(repository, "user-1")
        _r2, token2 = await await_create(repository, "user-1")
        _r3, token3 = await await_create(repository, "user-2")

        response = client.post(
            "/api/identity/session/revoke",
            json={
                "event_type": "identity.user_logged_out",
                "user_id": "user-1",
                "scope": "all",
                "occurred_at": "2026-12-04T00:00:00+00:00",
            },
        )

        assert response.status_code == 204

        #  ** user-1 的会话没了 **。
        assert await await_find(repository, token1) is None
        assert await await_find(repository, token2) is None
        #  ** user-2 的还在 **。
        assert await await_find(repository, token3) is not None

    @pytest.mark.asyncio
    async def test_revoke_rejects_bad_signature(
        self,
        client: TestClient,
        repository: InMemorySessionRepository,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """⚠️ **签名不对要拒** —— ** 不然谁都能让你作废别人的会话 **。

        Args:
            client: 测试客户端
            repository: 会话仓储
            monkeypatch: pytest 的补丁工具
        """
        monkeypatch.setenv("SITE_LOGOUT_SECRET", "expected-secret")

        _r1, token1 = await await_create(repository, "user-1")

        response = client.post(
            "/api/identity/session/revoke",
            json={
                "event_type": "identity.user_logged_out",
                "user_id": "user-1",
                "scope": "all",
                "occurred_at": "2026-12-04T00:00:00+00:00",
            },
            headers={"X-Scholar-Signature": "wrong"},
        )

        assert response.status_code == 401
        #  ** 会话还在 **。
        assert await await_find(repository, token1) is not None

    @pytest.mark.asyncio
    async def test_revoke_accepts_correct_signature(
        self,
        client: TestClient,
        repository: InMemorySessionRepository,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """⚠️ **签名对了要通过**。

        Args:
            client: 测试客户端
            repository: 会话仓储
            monkeypatch: pytest 的补丁工具
        """
        monkeypatch.setenv("SITE_LOGOUT_SECRET", "expected-secret")

        _r1, token1 = await await_create(repository, "user-1")

        body = {
            "event_type": "identity.user_logged_out",
            "user_id": "user-1",
            "scope": "all",
            "occurred_at": "2026-12-04T00:00:00+00:00",
        }
        payload = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        signature = hmac.new(
            b"expected-secret",
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        response = client.post(
            "/api/identity/session/revoke",
            json=body,
            headers={"X-Scholar-Signature": signature},
        )

        assert response.status_code == 204
        assert await await_find(repository, token1) is None
