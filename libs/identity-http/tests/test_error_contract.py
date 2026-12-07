"""错误响应契约的测试 —— ** 前端按 `code` 显示话术 **。

**这些测试锁的是「跨端契约」**——
    · ** 业务错误 **→ `{"code": ..., "message": ...}` **；
    · ** 校验错误（422）**→ ** 也要是 ** `{"code": ..., "message": ...}` **。

---

## ⚠️ 为什么 422 也要统一

**FastAPI 默认返回的是数组**：

```json
{"detail": [{"type": "extra_forbidden", "loc": ["body", "method"], "msg": "..."}]}
```

**前端的 `readError()` 读的是 `body.code`**——
**数组里没有 `code`**，
**两条路（`body.code` / `body.detail?.code`）都落空**，
**⇒ 退化成 `server_error`**，
**⇒ 用户看到「服务出错了，请稍后再试」**，
**真正的错误被完全掩盖**。

**⇒ 这个测试锁住「所有错误都有 code」**。

⚠️ ** ⚠️ 错误码**不带前缀**——
   ** 前端 `toMessageKey` 的 key 是 `invalid_credentials` / `invalid_request` 这种 **，
   ** ** 加了 `identity.` 前缀前端就认不出来 **。
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from identity_http.app import create_app


@pytest.fixture
def client() -> TestClient:
    """建一个测试客户端。

    Returns:
        测试客户端
    """
    return TestClient(create_app())


class TestErrorContract:
    """错误响应的统一契约。"""

    def test_validation_error_has_code(self, client: TestClient) -> None:
        """⚠️ **422 也要有 `code`**。

        ** 发一个多字段的请求 **——
        ** 后端 `extra="forbid"` 会拒 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "a@b.com",
                "password": "Tr0ub4dor&3-Kestrel",
                "confirmPassword": "Tr0ub4dor&3-Kestrel",
                "displayName": "测试",
            },
        )

        assert response.status_code == 422

        body = response.json()
        #  ⚠️ 必须有 `code` ——
        #   ** 没有的话前端只能显示「服务出错了」**。
        assert body["code"] == "invalid_request"
        assert body["message"]

    def test_validation_error_has_details(self, client: TestClient) -> None:
        """⚠️ **细节也要给** —— ** 后端日志能查 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "a@b.com",
                "confirmPassword": "Tr0ub4dor&3-Kestrel",
            },
        )

        body = response.json()
        assert "details" in body
        assert body["details"]
        #  ** 细节里要指明是哪个字段 **。
        #  ⚠️ 字段名是**原样**的（** `body.confirmPassword` **）——
        #   ** 后端日志要能照着它定位问题 **。
        assert any("confirmPassword" in detail["field"] for detail in body["details"])

    def test_business_error_has_code(self, client: TestClient) -> None:
        """⚠️ **业务错误也要有 `code`**（** 一直都有 **）。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "nobody@example.com",
                "password": "wrong-password-123",
            },
        )

        assert response.status_code == 401
        body = response.json()
        assert body["code"] == "invalid_credentials"
        assert body["message"]

    def test_missing_field_has_code(self, client: TestClient) -> None:
        """⚠️ ** 缺字段也要有 `code` **。

        ** 用注册端点测 **——
        ** 那边的 `email` 是必填 **，** 缺了必然 422 **。

        Args:
            client: 测试客户端
        """
        response = client.post("/api/v1/auth/sign-up", json={})

        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "invalid_request"

    def test_code_is_unprefixed(self, client: TestClient) -> None:
        """⚠️ ** 错误码不带前缀 **。

        ** ** 前端 `toMessageKey` 的 key 就是无前缀的 **。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "nobody@example.com",
                "password": "wrong-password-123",
            },
        )

        code = response.json()["code"]
        assert not code.startswith("identity.")


class TestMeEndpoint:
    """`/session/me` 的契约。"""

    def test_me_returns_401_without_cookie(self, client: TestClient) -> None:
        """⚠️ **没 cookie 要 401 **。

        Args:
            client: 测试客户端
        """
        response = client.get("/api/v1/auth/session/me")

        assert response.status_code == 401
        body = response.json()
        assert body["code"] == "not_authenticated"
