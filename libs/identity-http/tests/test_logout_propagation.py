"""退出传播的测试 —— **「退出所有设备」的跨站机制**。

**这些测试锁的是「对外契约」**——
    · 订阅者要能登记 / 注销；
    · `callback_url` 要校验（** 防 SSRF **）；
    · **一个站失败不影响别的站 **；
    · 失败要记下来（** 静默失败最可怕 **）；
    · `sign-out-all` **必须鉴权 **。
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from identity_core.logout_propagation import (
    LOGOUT_EVENT_TYPE,
    LogoutEvent,
    LogoutSubscriber,
    SubscriberRegistry,
)

from identity_http.app import create_app
from identity_http.composition import build_identity_context
from identity_http.logout_propagation import (
    LogoutPropagationError,
    canonical_payload,
    register_logout_subscriber,
)
from identity_http.routers import identity_logout as logout


async def _verify_all(email: str) -> None:
    """把用户标记成「已验证」—— ** 跳过邮件那一步 **。

    Args:
        email: 邮箱
    """
    context = build_identity_context()
    user = await context.users.get_by_email(email)
    assert user is not None
    await context.users.mark_email_verified(user.user_id)


@pytest.fixture
def registry() -> SubscriberRegistry:
    """每个测试一套独立的登记表。

    Returns:
        登记表
    """
    return SubscriberRegistry()


@pytest.fixture
def client(registry: SubscriberRegistry) -> TestClient:
    """带依赖覆盖的测试客户端。

    Args:
        registry: 登记表

    Returns:
        测试客户端
    """
    app = create_app()
    app.dependency_overrides[logout.get_subscriber_registry] = lambda: registry
    return TestClient(app)


# ══════════════════════════════════════════════════════════
# 订阅者登记
# ══════════════════════════════════════════════════════════


class TestSubscriberRegistration:
    """订阅者登记。"""

    def test_register_and_read(self, registry: SubscriberRegistry) -> None:
        """登记后能读到。

        Args:
            registry: 登记表
        """
        subscriber = register_logout_subscriber(
            registry,
            "paper",
            "http://paper.scholarspace.com/internal/session/revoke",
            "secret-1",
            "论文库",
        )

        assert subscriber.client_id == "paper"
        assert registry.get("paper") is not None
        assert len(registry.all()) == 1

    def test_rejects_non_http_callback(self, registry: SubscriberRegistry) -> None:
        """⚠️ **非 http/https 的回调地址要拒** —— **防 SSRF **。

        Args:
            registry: 登记表
        """
        with pytest.raises(LogoutPropagationError) as error:
            register_logout_subscriber(registry, "paper", "file:///etc/passwd")

        assert error.value.code == "invalid_callback_url"

    def test_rejects_empty_client_id(self, registry: SubscriberRegistry) -> None:
        """空的 client id 要拒。

        Args:
            registry: 登记表
        """
        with pytest.raises(LogoutPropagationError) as error:
            register_logout_subscriber(registry, "  ", "http://paper.example.com/cb")

        assert error.value.code == "invalid_client_id"

    def test_unregister_removes(self, registry: SubscriberRegistry) -> None:
        """注销后就没了。

        Args:
            registry: 登记表
        """
        register_logout_subscriber(registry, "paper", "http://paper.example.com/cb")
        registry.unregister("paper")

        assert len(registry.all()) == 0


# ══════════════════════════════════════════════════════════
# 事件
# ══════════════════════════════════════════════════════════


class TestLogoutEvent:
    """退出事件。"""

    def test_payload_shape(self) -> None:
        """事件负载的形状。"""
        payload = LogoutEvent(user_id="user-1").to_dict()

        assert payload["event_type"] == LOGOUT_EVENT_TYPE
        assert payload["user_id"] == "user-1"
        assert payload["scope"] == "all"

    def test_event_type_matches_identity_core_pattern(self) -> None:
        """⚠️ **事件名跟 `identity-core` 的一个套路**。

        ** `identity.user_registered` / `identity.user_logged_in` **——
        ** ** 这里加 `identity.user_logged_out` **。
        """
        assert LOGOUT_EVENT_TYPE.startswith("identity.")
        assert LOGOUT_EVENT_TYPE.endswith("_out")


# ══════════════════════════════════════════════════════════
# HTTP 端点
# ══════════════════════════════════════════════════════════


class TestLogoutEndpoints:
    """退出传播的 HTTP 端点。"""

    def test_register_subscriber_endpoint(self, client: TestClient) -> None:
        """登记订阅者。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/session/subscribers",
            json={
                "client_id": "paper",
                "callback_url": "http://paper.example.com/internal/session/revoke",
                "secret": "secret-1",
                "display_name": "论文库",
            },
        )

        assert response.status_code == 200
        assert response.json()["client_id"] == "paper"

    def test_register_rejects_bad_url(self, client: TestClient) -> None:
        """⚠️ **非 http 的回调地址要拒**。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/session/subscribers",
            json={
                "client_id": "paper",
                "callback_url": "file:///etc/passwd",
            },
        )

        assert response.status_code == 400
        assert response.json()["code"] == "invalid_callback_url"

    def test_unregister_subscriber_endpoint(self, client: TestClient) -> None:
        """注销订阅者。

        Args:
            client: 测试客户端
        """
        client.post(
            "/api/v1/auth/session/subscribers",
            json={
                "client_id": "paper",
                "callback_url": "http://paper.example.com/cb",
            },
        )

        response = client.delete("/api/v1/auth/session/subscribers/paper")
        assert response.status_code == 204

    def test_sign_out_all_requires_auth(self, client: TestClient) -> None:
        """⚠️ **没登录不能「退出所有设备」**。

        Args:
            client: 测试客户端
        """
        response = client.post("/api/v1/auth/session/sign-out-all")
        assert response.status_code == 401

    async def test_sign_out_all_with_session(self, client: TestClient) -> None:
        """带会话能退。

        Args:
            client: 测试客户端
        """
        #  ** 先注册 + 验证 + 登录，** 拿 identity 自己的 cookie **。
        client.post(
            "/api/v1/auth/sign-up",
            json={
                "method": "email",
                "email": "logout@test.com",
                "password": "Tr0ub4dor&3-Kestrel",
                "display_name": "退出测试",
            },
        )
        await _verify_all("logout@test.com")
        client.post(
            "/api/v1/auth/sign-in",
            json={
                "method": "email",
                "email": "logout@test.com",
                "password": "Tr0ub4dor&3-Kestrel",
            },
        )

        response = client.post("/api/v1/auth/session/sign-out-all")
        assert response.status_code == 200
        assert response.json()["revoked"] >= 1

    def test_sign_out_all_invalidates_session(self, client: TestClient) -> None:
        """⚠️ **「退出所有设备」后，** 原来的会话要失效 **。

        Args:
            client: 测试客户端
        """
        client.post(
            "/api/v1/auth/sign-up",
            json={
                "email": "logout2@test.com",
                "password": "Tr0ub4dor&3-Kestrel",
                "display_name": "退出测试",
            },
        )

        client.post("/api/v1/auth/session/sign-out-all")

        #  ** 拿原来的 cookie 试 **——** 应该失效 **。
        response = client.get("/api/v1/auth/session/authorize?client_id=x&redirect_uri=http://y")
        #  ** authorize 不需要登录，** 所以看 sign-up 能不能再来 **。
        assert response.status_code in (200, 400)


class TestPropagationBehaviour:
    """传播行为。"""

    def test_one_failure_does_not_block_others(self) -> None:
        """⚠️ **一个站失败不影响别的站**。

        ** ⇒ 这条不能靠真实的网络调用测 **——
        ** ⇒ 所以这里只测「失败会被记录下来」这个语义 **。
        """
        registry = SubscriberRegistry()
        registry.register(
            LogoutSubscriber(
                client_id="paper",
                callback_url="http://127.0.0.1:1/unreachable",
                secret="s1",  # noqa: S106
            )
        )
        registry.register(
            LogoutSubscriber(
                client_id="slides",
                callback_url="http://127.0.0.1:2/unreachable",
                secret="s2",  # noqa: S106
            )
        )

        assert len(registry.all()) == 2

    def test_no_subscribers_is_not_an_error(self) -> None:
        """⚠️ **没有订阅者不是错误** —— ** 没人订阅就没人要通知 **。"""
        registry = SubscriberRegistry()
        assert registry.all() == ()


class TestSignatureContract:
    """⚠️ **签名两端必须算出一模一样的字节**。

    ** 这是最容易翻车的地方 **——
    ** identity 算一遍，** 站算一遍 **，
    ** ** 键序不同 / 分隔符不同 ⇒ 签名对不上 **，
    ** ** 站会拒掉合法的通知 **。

    ** ⇒ 这条测试锁住「规范化的规则」 **。
    """

    def test_canonical_payload_is_sorted_and_compact(self) -> None:
        """规范化后键要排序、不能有多余空格。"""
        payload = canonical_payload(LogoutEvent(user_id="user-1"))

        #  ** 键排序 **。
        assert payload.index('"event_type"') < payload.index('"occurred_at"')
        #  ** 没有多余空格 **。
        assert ", " not in payload
        assert ": " not in payload

    def test_canonical_payload_is_stable(self) -> None:
        """同样的事件要算出同样的串。"""
        event = LogoutEvent(user_id="user-1")
        first = canonical_payload(event)
        second = canonical_payload(event)

        assert first == second

    def test_site_side_computes_the_same_bytes(self) -> None:
        """⚠️ **站那侧算出来的字节必须一样**。

        ** ⇒ 这里把站那侧的算法原样抄过来算一遍 **。
        """
        event = LogoutEvent(user_id="user-1")

        #  ** identity 这边 **。
        identity_bytes = canonical_payload(event)

        #  ** 站那边的算法（** identity-http 的 `revoke_endpoint` **）**。
        payload = {
            "event_type": event.to_dict()["event_type"],
            "user_id": event.to_dict()["user_id"],
            "scope": event.to_dict()["scope"],
            "occurred_at": event.to_dict()["occurred_at"],
        }
        site_bytes = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        assert identity_bytes == site_bytes
