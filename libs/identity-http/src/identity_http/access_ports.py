"""角色来源 —— ** 「这个用户有哪些角色」的契约 **。

=====================================================================
⚠️ 为什么角色不在 identity 仓
=====================================================================

** ADR-0017 的分工 **：
- ** `identity`（独立仓）** = **「你是谁」**（** User / Identity / Credential **）；
- ** `auth`（组装仓）** = **「你能做什么」**（** Role / Permission / AdminGrant **）。

** ⇒ 角色**在组装仓 **。

** ⇒ identity 要用角色 **⇒ ** **得问组装仓 **。

=====================================================================
⚠️ 怎么问
=====================================================================

** 组装仓的 `auth` 服务**有网关签名机制 **：
```
X-Scholar-User-Id: <uuid>
X-Scholar-Roles: admin,editor
X-Scholar-Ts: <unix ts>
X-Scholar-Sig: <HMAC-SHA256(user_id:roles:ts, GATEWAY_SECRET)>
```

** ⇒ identity 用同一把密钥签名 **，
** ** 下游服务验签后才认 **。

** ⚠️ 密钥从环境变量读 **——
** ** ** 绝不能硬编码 **。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = [
    "RoleProvider",
]


@runtime_checkable
class RoleProvider(Protocol):
    """角色来源。"""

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
        ...
