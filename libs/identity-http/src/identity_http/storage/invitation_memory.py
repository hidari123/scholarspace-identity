"""邀请的内存实现 —— ** 测试用 **。

⚠️ ** ⚠️ 生产环境要落库 **——
** ** ** 「谁邀请了谁」**要能查 **，
** ** ** ** 「邀请码用了没有」**要**原子地**判 **。
"""

from __future__ import annotations

from identity_core.invitation import Invitation

__all__ = ["InMemoryInvitationRepository"]


class InMemoryInvitationRepository:
    """邀请仓储（** 内存版 **）。"""

    def __init__(self) -> None:
        """初始化。"""
        self._invitations: dict[str, Invitation] = {}

    async def get_by_hash(self, code_hash: str) -> Invitation | None:
        """按哈希取一个邀请。

        Args:
            code_hash: 邀请码的哈希

        Returns:
            邀请；不存在返回 `None`
        """
        return self._invitations.get(code_hash)

    async def save(self, invitation: Invitation) -> None:
        """存一个邀请。

        Args:
            invitation: 邀请
        """
        self._invitations[invitation.code_hash] = invitation

    async def create(self, invitation: Invitation) -> Invitation:
        """建一个邀请。

        Args:
            invitation: 邀请

        Returns:
            建好的邀请
        """
        self._invitations[invitation.code_hash] = invitation
        return invitation
