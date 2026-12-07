"""角色来源的实现 —— ** 问组装仓要角色 **。

=====================================================================
⚠️ 为什么是 HTTP 调用
=====================================================================

** 角色**在组装仓的 `auth` 服务里 **（** ADR-0017 **）**。

** ⇒ identity 要用角色 **⇒ ** **得问它 **。

** ⚠️ 但这**不能**做成同步阻塞调用 **——
** ** ** 每个门户请求都要等一次网络往返 **，
** ** ** 门户会明显变慢 **。

** ⇒ 用**带超时的异步调用** **，
** ** ** 拿不到就当「没有角色」**（** 保守 **）。

=====================================================================
⚠️ 为什么不缓存
=====================================================================

** 角色会变 **（** 管理员随时可能撤权 **）。

** ⇒ 缓存会让「刚撤的权限还能用」**。

** ⇒ ** 不缓存 **——** 正确性优先 **。
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from identity_http.gateway import GATEWAY_SECRET_ENV, sign_gateway_headers

__all__ = [
    "HttpRoleProvider",
    "StaticRoleProvider",
    "build_role_provider",
]

#: 组装仓 `auth` 服务的默认地址。
DEFAULT_AUTH_URL = "http://127.0.0.1:8001"

#: 请求超时（秒）。
DEFAULT_TIMEOUT_SECONDS = 3.0


@dataclass(frozen=True, slots=True)
class HttpRoleProvider:
    """通过 HTTP 问组装仓要角色。

    ⚠️ ** 只用 `httpx` **（** `identity-providers` 已经依赖它 **）——
    ** ** ** 零新增依赖 **。
    """

    #: 组装仓 `auth` 服务的地址。
    base_url: str = DEFAULT_AUTH_URL

    #: 请求超时（秒）。
    timeout: float = DEFAULT_TIMEOUT_SECONDS

    #: 网关密钥 —— ** ** 下游服务要验签 **。
    gateway_secret: str = ""

    async def roles_of(self, user_id: str) -> frozenset[str]:
        """取一个用户的角色。

        ⚠️ ** ⚠️ 拿不到就当「没有角色」**——
        ** ** ** 拿不到**不等于**有权限 **，
        ** ** ** 保守一点更安全 **。

        Args:
            user_id: 用户 ID

        Returns:
            角色集合
        """
        url = f"{self.base_url.rstrip('/')}/api/admin/users/{user_id}/roles"

        #  ⚠️ ⚠️ ⚠️ 必须签名 ⚠⚠️ ⚠═
        #   ** 下游服务**只认带签名的请求 **——
        #   ** ** 「能直连后端」**不等于**「能伪造身份」**。
        #   ** ** 没配密钥 **⇒ ** ** 当没有角色 **。
        if not self.gateway_secret:
            return frozenset()

        try:
            headers = sign_gateway_headers(
                user_id,
                [],
                self.gateway_secret,
            ).as_dict()
        except ValueError:
            return frozenset()

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=headers)
                if not response.is_success:
                    return frozenset()
                body = response.json()
        except (httpx.HTTPError, ValueError, OSError):
            return frozenset()

        roles = body.get("roles") if isinstance(body, dict) else None
        if not isinstance(roles, list):
            return frozenset()

        return frozenset(str(role) for role in roles)


@dataclass(frozen=True, slots=True)
class StaticRoleProvider:
    """固定的角色来源 —— ** 测试用 **。

    ⚠️ ** 生产环境别用这个 **——
    ** ** ** 权限判断必须来自真实的授权记录 **。
    """

    #: user_id → 角色。
    roles: dict[str, frozenset[str]]

    async def roles_of(self, user_id: str) -> frozenset[str]:
        """取一个用户的角色。

        Args:
            user_id: 用户 ID

        Returns:
            角色集合
        """
        return self.roles.get(user_id, frozenset())


def build_role_provider() -> HttpRoleProvider:
    """组装角色来源。

    ⚠️ ** 地址从环境变量读 **——
    ** ** ** 部署相关的地址不能写死 **。

    Returns:
        角色来源
    """
    return HttpRoleProvider(
        base_url=os.environ.get("SCHOLARSPACE_AUTH_URL", DEFAULT_AUTH_URL),
        timeout=float(os.environ.get("SCHOLARSPACE_AUTH_TIMEOUT", DEFAULT_TIMEOUT_SECONDS)),
        gateway_secret=os.environ.get(GATEWAY_SECRET_ENV, ""),
    )
