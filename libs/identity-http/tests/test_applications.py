"""应用模型的测试 —— ** 门户要渲染的卡片 **。

**这些测试锁的是「对外契约」**——
    · 没配 `launch_url` 的应用**不出现在门户上**；
    · ** 被隐藏的应用不出现**（** 但还能直接访问 **）；
    · 角色限制生效；
    · ** 响应里不含任何密钥 **。
"""

from __future__ import annotations

import pytest
from identity_core.application import Application, ApplicationIcon

from identity_http.applications import (
    ApplicationRegistry,
    build_applications,
)


class TestApplicationVisibility:
    """应用可见性 —— ** authentik 的三条规则 **。

    > 「应用面板上显示一个应用的条件：
    > ** 用户有访问权 + 应用有受支持的启动 URL + 「从应用面板隐藏」是关的 **。」
    """

    def test_no_launch_url_is_hidden(self) -> None:
        """⚠️ **没有启动 URL 不显示** —— ** 没地方可跳 **。"""
        app = Application(app_id="x", name="X", launch_url="")

        assert app.is_visible_to(frozenset()) is False

    def test_hidden_from_portal_is_hidden(self) -> None:
        """⚠️ **被隐藏的不显示** —— ** 但还能通过 URL 直接访问 **。"""
        app = Application(
            app_id="x",
            name="X",
            launch_url="https://x.example.com",
            hidden_from_portal=True,
        )

        assert app.is_visible_to(frozenset()) is False

    def test_no_role_restriction_is_visible_to_all(self) -> None:
        """⚠️ **没绑角色 = 所有登录用户都能用**（** authentik 的默认 **）。"""
        app = Application(app_id="x", name="X", launch_url="https://x.example.com")

        assert app.is_visible_to(frozenset()) is True
        assert app.is_visible_to(frozenset({"member"})) is True

    def test_role_restriction_filters(self) -> None:
        """⚠️ **有角色限制就按角色过滤**。"""
        app = Application(
            app_id="x",
            name="X",
            launch_url="https://x.example.com",
            allowed_roles=("platform_admin",),
        )

        assert app.is_visible_to(frozenset({"member"})) is False
        assert app.is_visible_to(frozenset({"platform_admin"})) is True


class TestApplicationSerialization:
    """序列化。"""

    def test_to_dict_has_no_secrets(self) -> None:
        """⚠️ **不含任何密钥** —— ** 前端可以直接拿 **。"""
        app = Application(
            app_id="paper",
            name="论文库",
            launch_url="https://paper.example.com",
            icon=ApplicationIcon(kind="emoji", value="📄"),
        )

        payload = app.to_dict()

        #  ** ⚠️ 不能有 secret 相关的字段 **。
        assert "client_secret" not in payload
        assert "secret" not in payload
        assert payload["app_id"] == "paper"
        assert payload["icon"]["value"] == "📄"


class TestApplicationRegistry:
    """注册表。"""

    def test_sorted_by_order(self) -> None:
        """按 order 排序。"""
        registry = ApplicationRegistry(
            applications={
                "b": Application(app_id="b", name="B", launch_url="https://b", order=2),
                "a": Application(app_id="a", name="A", launch_url="https://a", order=1),
            }
        )

        assert [app.app_id for app in registry.all()] == ["a", "b"]

    def test_visible_to_filters(self) -> None:
        """按角色过滤。"""
        registry = ApplicationRegistry(
            applications={
                "public": Application(app_id="public", name="P", launch_url="https://p"),
                "admin": Application(
                    app_id="admin",
                    name="A",
                    launch_url="https://a",
                    allowed_roles=("platform_admin",),
                ),
            }
        )

        assert [app.app_id for app in registry.visible_to(frozenset())] == ["public"]
        assert [app.app_id for app in registry.visible_to(frozenset({"platform_admin"}))] == [
            "public",
            "admin",
        ]


class TestBuildApplications:
    """从环境变量组装。"""

    def test_no_env_means_no_apps(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """⚠️ **没配 URL 就不显示** —— ** 显示一张点不开的卡片没意义 **。"""
        for app_id in ("paper", "slides", "orchestra", "community"):
            monkeypatch.delenv(f"SCHOLARSPACE_APP_{app_id.upper()}_URL", raising=False)

        registry = build_applications()

        assert registry.all() == ()

    def test_env_fills_launch_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """⚠️ **环境变量填 launch_url**。"""
        monkeypatch.setenv("SCHOLARSPACE_APP_PAPER_URL", "http://127.0.0.1:3113")

        registry = build_applications()

        paper = registry.get("paper")
        assert paper is not None
        assert paper.launch_url == "http://127.0.0.1:3113"
        #  ** 没配的不出现 **。
        assert registry.get("slides") is None
