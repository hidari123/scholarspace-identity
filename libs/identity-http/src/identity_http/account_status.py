"""账号状态 —— ** 「这人被停用了吗」**。

=====================================================================
⚠️ 为什么要有这一层
=====================================================================

** 组装仓有 `POST /api/admin/users/{id}/suspend` **——
** ** ** ** 停用是** auth 侧的决定 **（** ADR-0017 **）**。

** ⚠️ ⚠️ ⚠️ 但之前 **identity 登录的时候**根本不看这个状态 **——
** ** ** ** ** 结果**「停用一个用户」是假的 **——
** ** ** ** ** ** 停了**照样能登录、能用** **。

** ⇒ ** 登录前**问一句 auth **。

=====================================================================
⚠️ 为什么问 auth 而不是 identity 自己记
=====================================================================

** ADR-0017 的分工 **：
- ** `identity`（独立仓）** = **「你是谁」**；
- ** `auth`（组装仓）** = **「你能做什么」** —— ** ** 停用**在这里 **。

** ⇒ ** 停用**是「还能不能进」**的问题 **——
** ** ** ** ** 它归 auth **。

=====================================================================
⚠️ ⚠️ 拿不到怎么办
=====================================================================

** auth 挂了 **⇒ ** ** ** ** ** 两种选择 **：

| 选择 | 后果 |
|---|---|
| ** 当「没停用」** | ** ** ** ** ** auth 挂了**所有人**都能进 ** |
| ** 当「停用了」** | ** ** ** ** ** auth 挂了**所有人**都进不去 ** |

** ⇒ ** 选**「当没停用」**——
** ** ** ** ** ** 停用**是**保护措施**，
** ** ** ** ** 但**「服务不可用」不该变成「拒绝所有登录」**。

** ⚠️ ** ** 这是**明确的取舍**，** 不是疏忽 **。
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from identity_http.gateway import sign_gateway_headers

__all__ = [
    "AccountStatus",
    "AccountStatusChecker",
    "build_account_status_checker",
]

#: HTTP 200 —— ** 查到了 **。
HTTP_OK = 200


@dataclass(frozen=True, slots=True)
class AccountStatus:
    """账号状态。"""

    #: 被停用了吗。
    suspended: bool = False

    #: 查到了吗 —— ** false = 没查到 **。
    known: bool = True


@dataclass(frozen=True, slots=True)
class AccountStatusChecker:
    """账号状态查询器 —— ** 问 auth **。

    ⚠️ ** 只在服务端用 **——
    ** ** ** ** ** 网关签名**是 secret **。

    ⚠️ ** ⚠️ ** 拿不到**当「没停用」**——
    ** ** ** ** ** auth 挂了**不该**变成「拒绝所有登录」**。
    """

    #: auth 服务的地址。
    base_url: str = "http://127.0.0.1:8001"

    #: 网关密钥。
    gateway_secret: str = ""

    #: 请求超时（秒）。
    timeout: float = 3.0

    async def status_of(self, user_id: str) -> AccountStatus:
        """查一个账号的状态。

        Args:
            user_id: 用户 ID

        Returns:
            账号状态
        """
        if not self.gateway_secret:
            #  ** ⚠️ 没配密钥 **⇒ ** ** ** 查不了 **⇒ ** ** 当「没停用」**。
            return AccountStatus(suspended=False, known=False)

        try:
            headers = sign_gateway_headers(
                user_id,
                [],
                self.gateway_secret,
            ).as_dict()
        except ValueError:
            return AccountStatus(suspended=False, known=False)

        url = f"{self.base_url.rstrip('/')}/api/admin/users/{user_id}/status"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=headers)
        except (httpx.HTTPError, OSError):
            #  ** ⚠️ 连不上 **⇒ ** ** ** 当「没停用」**。
            return AccountStatus(suspended=False, known=False)

        if response.status_code != HTTP_OK:
            return AccountStatus(suspended=False, known=False)

        try:
            body = response.json()
        except ValueError:
            return AccountStatus(suspended=False, known=False)

        suspended = body.get("status") == "suspended" if isinstance(body, dict) else False
        return AccountStatus(suspended=suspended, known=True)


def build_account_status_checker() -> AccountStatusChecker:
    """组装账号状态查询器。

    Returns:
        查询器
    """
    return AccountStatusChecker(
        base_url=os.environ.get("SCHOLARSPACE_AUTH_URL", "http://127.0.0.1:8001"),
        gateway_secret=os.environ.get("SCHOLARSPAWN_GATEWAY_SECRET", ""),
    )
