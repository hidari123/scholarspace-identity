"""跨站授权的内存实现。

=====================================================================
为什么是内存实现
=====================================================================

** 和现有的 `identity_memory.py` 一样 **——
** ** 端口在应用层 **，** 实现在基础设施层 **，
** ** 路由只认端口 **，** 换实现不用改路由 **。

** 生产环境换成 PostgreSQL **——
** ** 这一层是「可替换」的设计 **。
"""

from __future__ import annotations

import hmac
import os

from identity_core.cross_site import AuthorizationCode, ClientRegistration

__all__ = [
    "InMemoryAuthorizationCodeRepository",
    "StaticClientRegistry",
]

#: 一条 client 配置的字段数 —— ** client_id:secret:redirect1,redirect2 **。
_CLIENT_ENTRY_PARTS = 3


class InMemoryAuthorizationCodeRepository:
    """内存版授权码仓储。

    ** 「取出即删除」** —— 同一个授权码不能用第二次。
    """

    __slots__ = ("_codes",)

    def __init__(self) -> None:
        """建一个空仓储。"""
        self._codes: dict[str, AuthorizationCode] = {}

    async def put(self, code: AuthorizationCode) -> None:
        """存一个授权码。

        Args:
            code: 授权码
        """
        self._codes[code.code] = code

    async def take(self, code: str) -> AuthorizationCode | None:
        """取出并删除一个授权码。

        **「取出即删除」** —— 同一个授权码不能用第二次。

        Args:
            code: 授权码串

        Returns:
            授权码；不存在（或已用过）返回 `None`
        """
        return self._codes.pop(code, None)

    async def count(self) -> int:
        """当前存着几个授权码。

        Returns:
            数量
        """
        return len(self._codes)


class StaticClientRegistry:
    """站注册表 —— ** 从环境变量读 **。

    ======================================================================
    为什么从环境变量读
    ======================================================================

    ** client_secret 绝不能进代码库 **——
    ** 进了 git 历史就等于公开了 **。

    ** 环境变量的格式 **——
    ```
    SCHOLARSPACE_AUTH_CLIENTS=paper:secret1:http://127.0.0.1:3113/auth/callback,https://paper.scholarspace.com/auth/callback;slides:secret2:...
    ```
    ** 格式 **：`client_id:client_secret:redirect_uri1,redirect_uri2;...`

    ** ⇒ 本地开发可以在 `.env` 里配 **，
    ** ⇒ 生产环境由部署平台注入 **。
    """

    __slots__ = ("_clients",)

    #: 环境变量名。
    ENV_NAME = "SCHOLARSPACE_AUTH_CLIENTS"

    def __init__(self, clients: dict[str, ClientRegistration] | None = None) -> None:
        """建注册表。

        Args:
            clients: 站注册表（** 不给就从环境变量读 **）
        """
        self._clients: dict[str, ClientRegistration] = clients or self._from_env()

    @classmethod
    def _from_env(cls) -> dict[str, ClientRegistration]:
        """从环境变量解析站注册表。

        Returns:
            client id → 注册信息
        """
        raw = os.environ.get(cls.ENV_NAME, "")
        clients: dict[str, ClientRegistration] = {}

        for raw_entry in raw.split(";"):
            entry = raw_entry.strip()
            if not entry:
                continue

            #  ** client_id:secret:redirect1,redirect2 **——
            parts = entry.split(":", 2)
            if len(parts) != _CLIENT_ENTRY_PARTS:
                continue

            client_id, secret, redirects = parts
            client_id = client_id.strip()
            secret = secret.strip()
            redirect_uris = tuple(
                uri.strip() for uri in redirects.split(",") if uri.strip()
            )

            if not client_id or not secret or not redirect_uris:
                continue

            clients[client_id] = ClientRegistration(
                client_id=client_id,
                client_secret=secret,
                redirect_uris=redirect_uris,
                display_name=client_id,
            )

        return clients

    async def get(self, client_id: str) -> ClientRegistration | None:
        """按 client id 查站。

        Args:
            client_id: 站的 client id

        Returns:
            注册信息；没注册返回 `None`
        """
        return self._clients.get(client_id)

    async def verify_secret(self, client_id: str, client_secret: str) -> bool:
        """校验 client secret。

        ** ⚠️ 必须用常数时间比较 **——
        ** `==` 会在第一个不同的字节就返回 **，
        ** ** 攻击者能靠响应时间「猜」出 secret 的前缀 **。

        Args:
            client_id: 站的 client id
            client_secret: 站给的 secret

        Returns:
            对得上返回 `True`
        """
        client = self._clients.get(client_id)
        if client is None:
            #  ** ⚠️ 不能直接返回 False **——
            #   ** client 不存在时也走一次比较 **，
            #   ** ** 否则「client 存不存在」会泄露出去 **。
            hmac.compare_digest(b"\x00" * 32, client_secret.encode("utf-8"))
            return False

        return hmac.compare_digest(
            client.client_secret.encode("utf-8"),
            client_secret.encode("utf-8"),
        )
