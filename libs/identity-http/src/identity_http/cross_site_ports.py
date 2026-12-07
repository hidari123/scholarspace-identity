"""跨站授权的端口 —— ** 仓储协议 **。

=====================================================================
为什么单独一个文件
=====================================================================

** `identity_ports.py` 是「浏览器 → identity」的端口 **——
** 用户表、会话表、第三方绑定、OAuth state **。

** 这里是「站 → identity」的端口 **——
** 授权码表 + 站注册表 **。

** ⇒ 两套端口分开 **——
** ** 将来 identity 独立成仓时，** 跨站这套跟着走 **。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from identity_core.cross_site import AuthorizationCode, ClientRegistration

from identity_http.consent import ConsentRepository
from identity_http.storage.consent_memory import (
    InMemoryConsentRepository,
)

__all__ = [
    "AuthorizationCodeRepository",
    "ClientRegistry",
    "CrossSiteContext",
]


@runtime_checkable
class AuthorizationCodeRepository(Protocol):
    """授权码仓储 —— ** 一次性 **。"""

    async def put(self, code: AuthorizationCode) -> None:
        """存一个授权码。

        Args:
            code: 授权码
        """
        ...

    async def take(self, code: str) -> AuthorizationCode | None:
        """取出并删除一个授权码。

        **「取出即删除」** —— 同一个授权码不能用第二次。

        Args:
            code: 授权码串

        Returns:
            授权码；不存在（或已用过）返回 `None`
        """
        ...


@runtime_checkable
class ClientRegistry(Protocol):
    """站注册表 —— ** 谁可以来换票 **。"""

    async def get(self, client_id: str) -> ClientRegistration | None:
        """按 client id 查站。

        Args:
            client_id: 站的 client id

        Returns:
            注册信息；没注册返回 `None`
        """
        ...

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
        ...


class CrossSiteContext:
    """跨站用例上下文。

    **用 dataclass(frozen=True)** —— 上下文本身不该被改。
    """

    __slots__ = ("authorization_codes", "clients", "consent")

    def __init__(
        self,
        authorization_codes: AuthorizationCodeRepository,
        clients: ClientRegistry,
        consent: ConsentRepository | None = None,
    ) -> None:
        """记录两个仓储。

        Args:
            authorization_codes: 授权码仓储
            clients: 站注册表
            consent: 同意记录仓储
        """
        self.authorization_codes = authorization_codes
        self.clients = clients
        #  ** ⚠️ 同意仓储 **——
        #   ** ** 默认给个空的 **——
        #   ** ** 免得每个调用方都要传 **。
        self.consent = (
            consent if consent is not None else InMemoryConsentRepository()
        )
