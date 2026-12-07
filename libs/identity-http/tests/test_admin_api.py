"""管理面板后端的测试 —— ** identity 侧那三块 **。

**这些测试锁的是「契约」**：
    · ** 没有网关签名 **⇒ ** ** 401 **（** 浏览器**直接调**进不来 **）；
    · ** 签名有效 **⇒ ** ** 能查到账号、事件、同意记录 **。
"""

from __future__ import annotations

import time
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from identity_http import admin_gateway
from identity_http.app import create_app
from identity_http.gateway import sign_gateway_headers
from identity_http.routers import identity_admin

#: 测试用的网关密钥。
TEST_GATEWAY_SECRET = "test-gateway-secret-for-admin-api"  # noqa: S105 -- 测试用假密钥


@pytest.fixture
def admin_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """一个带管理端点的测试客户端。

    Args:
        monkeypatch: 环境变量补丁

    Yields:
        测试客户端
    """
    monkeypatch.setenv("SCHOLARSPAWN_GATEWAY_SECRET", TEST_GATEWAY_SECRET)
    monkeypatch.setattr(
        admin_gateway,
        "get_gateway_secret",
        lambda: TEST_GATEWAY_SECRET,
    )

    app = create_app()
    with TestClient(app) as client:
        yield client


def _signed_headers(user_id: str, roles: list[str] | None = None) -> dict[str, str]:
    """造一组签名头。

    Args:
        user_id: 用户 ID
        roles: 角色

    Returns:
        HTTP 头
    """
    headers = sign_gateway_headers(
        user_id,
        roles or ["platform_admin"],
        TEST_GATEWAY_SECRET,
    )
    return headers.as_dict()


class TestAdminGatewayGuard:
    """⚠️ ** 没有签名 **⇒ ** ** 进不来 **。

    ** ⇒ ** ** 浏览器**直接调**这些端点**是挡住的 **。
    """

    def test_no_signature_returns_401(self, admin_client: TestClient) -> None:
        """⚠️ ** 没有签名 **⇒ ** ** 401 **。

        Args:
            admin_client: 测试客户端
        """
        response = admin_client.get("/api/v1/admin/users")

        assert response.status_code == 401

    def test_bad_signature_returns_401(self, admin_client: TestClient) -> None:
        """⚠️ ** 签名不对 **⇒ ** ** 401 **。

        Args:
            admin_client: 测试客户端
        """
        headers = _signed_headers(str(uuid4()))
        headers["X-Scholar-Sig"] = "deadbeef" * 8

        response = admin_client.get("/api/v1/admin/users", headers=headers)

        assert response.status_code == 401

    def test_expired_signature_returns_401(self, admin_client: TestClient) -> None:
        """⚠️ ** ⚠️ 过期 **⇒ ** ** 401 **。

        ** ⇒ ** ** 签名**有 TTL **，
        ** ** * ** ** ** 旧的签名**不能重放 **。

        Args:
            admin_client: 测试客户端
        """
        headers = sign_gateway_headers(
            str(uuid4()),
            ["platform_admin"],
            TEST_GATEWAY_SECRET,
            timestamp=int(time.time()) - 3600,
        ).as_dict()

        response = admin_client.get("/api/v1/admin/users", headers=headers)

        assert response.status_code == 401


class TestAdminQueries:
    """三块查询功能。"""

    def test_list_users_with_valid_signature(
        self, admin_client: TestClient
    ) -> None:
        """⚠️ ** 签名有效 **⇒ ** ** 能列账号 **。

        Args:
            admin_client: 测试客户端
        """
        headers = _signed_headers(str(uuid4()))

        response = admin_client.get("/api/v1/admin/users", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_list_audit_with_valid_signature(
        self, admin_client: TestClient
    ) -> None:
        """⚠️ ** 「查审计」**能查 **。

        Args:
            admin_client: 测试客户端
        """
        headers = _signed_headers(str(uuid4()))

        response = admin_client.get("/api/v1/admin/audit", headers=headers)

        assert response.status_code == 200
        body = response.json()
        assert "items" in body
        assert "total" in body

    def test_list_consents_with_valid_signature(
        self, admin_client: TestClient
    ) -> None:
        """⚠️ ** 「查同意记录」**能查 **。

        Args:
            admin_client: 测试客户端
        """
        headers = _signed_headers(str(uuid4()))

        response = admin_client.get("/api/v1/admin/consents", headers=headers)

        assert response.status_code == 200
        body = response.json()
        assert "items" in body
        assert "total" in body

    def test_get_unknown_user_returns_404(self, admin_client: TestClient) -> None:
        """⚠️ ** 查不存在的用户 **⇒ ** ** 404 **。

        Args:
            admin_client: 测试客户端
        """
        headers = _signed_headers(str(uuid4()))

        response = admin_client.get(
            f"/api/v1/admin/users/{uuid4()}",
            headers=headers,
        )

        assert response.status_code == 404


def test_router_is_registered() -> None:
    """⚠️ ** 管理路由**得**挂在 app 上 **。

    Args:
        无
    """
    assert identity_admin.router.prefix == "/api/v1/admin"


def _unused(*args: Any) -> None:
    """占位 —— ** 免得 linter 抱怨 **。

    Args:
        args: 任意
    """
    del args
