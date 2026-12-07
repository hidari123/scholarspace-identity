"""账号状态的测试 —— ** 「这人被停用了吗」**。

**这些测试锁的是「契约」**——
    · ** 停用了 **⇒ ** ** 登录 **403 **；
    · ** 没停用 **⇒ ** ** 照常登录 **；
    · ** 查不到状态 **⇒ ** ** ** 当「没停用」**——
    ** ** ** ** ** auth 挂了**不该**变成「拒绝所有登录」**。
"""

from __future__ import annotations

from identity_http.account_status import (
    AccountStatus,
    AccountStatusChecker,
)


class TestAccountStatusChecker:
    """账号状态查询器。"""

    async def test_no_secret_means_unknown(self) -> None:
        """⚠️ ** ⚠️ 没配密钥 **⇒ ** ** ** 查不了 **⇒ ** ** 当「没停用」**。

        Args:
            无
        """
        checker = AccountStatusChecker(gateway_secret="")

        status = await checker.status_of("some-user")

        assert status.suspended is False
        assert status.known is False

    async def test_unreachable_service_means_not_suspended(self) -> None:
        """⚠️ ** ⚠️ ⚠️ 连不上 **⇒ ** ** ** 当「没停用」**。

        ** ⇒ ** auth 挂了**不该**变成「拒绝所有登录」**。

        Args:
            无
        """
        checker = AccountStatusChecker(
            base_url="http://127.0.0.1:59999",
            gateway_secret="secret",  # noqa: S106 -- 测试用假密钥
            timeout=0.5,
        )

        status = await checker.status_of("some-user")

        assert status.suspended is False
        assert status.known is False


class TestAccountStatus:
    """账号状态。"""

    def test_default_is_not_suspended(self) -> None:
        """⚠️ ** 默认**没停用 **。

        Args:
            无
        """
        status = AccountStatus()

        assert status.suspended is False
        assert status.known is True

    def test_suspended_flag(self) -> None:
        """⚠️ ** 停用标记**要能表达 **。

        Args:
            无
        """
        status = AccountStatus(suspended=True)

        assert status.suspended is True
