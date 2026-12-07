"""同意记录的内存实现 —— ** 测试用 **。

⚠️ ** ⚠️ 生产环境要落库 **——
** ** ** 同意记录是**有法律意义**的 **，
** ** ** 「谁在什么时候同意了什么」**要能查 **。
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from identity_core.consent import ConsentGrant, ConsentRequest

__all__ = ["InMemoryConsentRepository"]


class InMemoryConsentRepository:
    """同意记录仓储（** 内存版 **）。"""

    def __init__(self) -> None:
        """初始化。"""
        self._grants: dict[tuple[str, str], ConsentGrant] = {}
        self._requests: dict[str, ConsentRequest] = {}

    async def get_grant(self, client_id: str, user_id: str) -> ConsentGrant | None:
        """取一条同意记录。

        Args:
            client_id: client
            user_id: 用户

        Returns:
            同意记录；没有返回 `None`
        """
        return self._grants.get((client_id, user_id))

    async def save_grant(self, grant: ConsentGrant) -> None:
        """存一条同意记录。

        Args:
            grant: 同意记录
        """
        self._grants[(grant.client_id, grant.user_id)] = grant

    async def put_request(self, request: ConsentRequest) -> None:
        """存一条「待同意」的请求。

        Args:
            request: 请求
        """
        self._requests[request.request_id] = request

    async def take_request(self, request_id: str) -> ConsentRequest | None:
        """取并删除一条「待同意」的请求。

        Args:
            request_id: 请求 ID

        Returns:
            请求；不存在返回 `None`
        """
        return self._requests.pop(request_id, None)

    async def revoke(self, client_id: str, user_id: str) -> bool:
        """撤回同意。

        ⚠️ ** 撤回**不等于删除 **——
        ** ** ** 记录留着，** ** `revoked_at` 打上 **。

        Args:
            client_id: client
            user_id: 用户

        Returns:
            真的撤回了返回 `True`
        """
        key = (client_id, user_id)
        grant = self._grants.get(key)
        if grant is None or not grant.is_active():
            return False
        self._grants[key] = replace(grant, revoked_at=datetime.now(UTC))
        return True

    async def list_all_grants(self) -> tuple[ConsentGrant, ...]:
        """列出**全部**同意记录。

        ⚠️ ** 包括**已撤回的** ——
        ** ** * ** ** 「查同意记录」**要能查到**历史**，
        ** ** * * ** ** 撤回**只是打个时间戳 **。

        Returns:
            全部同意记录
        """
        return tuple(self._grants.values())
