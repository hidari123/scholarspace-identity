"""冒充会话的内存实现 —— ** 测试用 **。

⚠️ ** ⚠️ 生产环境要落库 **——
** ** ** 「谁冒充了谁、理由是什么、待了多久」**要能查 **。
"""

from __future__ import annotations

from identity_core.impersonation import ImpersonationSession

__all__ = ["InMemoryImpersonationRepository"]


class InMemoryImpersonationRepository:
    """冒充会话仓储（** 内存版 **）。"""

    def __init__(self) -> None:
        """初始化。"""
        self._sessions: dict[str, ImpersonationSession] = {}

    async def get(self, session_id: str) -> ImpersonationSession | None:
        """取一次冒充会话。

        Args:
            session_id: 冒充会话 ID

        Returns:
            冒充会话；不存在返回 `None`
        """
        return self._sessions.get(session_id)

    async def save(self, session: ImpersonationSession) -> None:
        """存一次冒充会话。

        Args:
            session: 冒充会话
        """
        self._sessions[session.session_id] = session

    async def active_for(self, actor_id: str) -> ImpersonationSession | None:
        """取一个管理员**当前**的冒充会话。

        ⚠️ ** 只认「还生效的」**——
        ** ** ** 结束了的不算 **。

        Args:
            actor_id: 管理员 user_id

        Returns:
            冒充会话；没有返回 `None`
        """
        for session in self._sessions.values():
            if session.actor_id == actor_id and session.is_active():
                return session
        return None
