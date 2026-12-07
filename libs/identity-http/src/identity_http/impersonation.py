"""管理员冒充的用例 —— ** 「以某个用户的身份看东西」**。

=====================================================================
⚠️ 流程
=====================================================================

```
管理员 → POST /impersonation  { target_id, reason, duration? }
   ↓
检查理由（** 空白 ⇒ 拒绝 **）
   ↓
建冒充会话 + 建目标用户的会话
   ↓
发两个事件：IMPERSONATION_STARTED
   ↓
返回目标会话的 token（** 浏览器换成它 **）

...

管理员 → DELETE /impersonation/{session_id}
   ↓
结束冒充会话
   ↓
发事件：IMPERSONATION_ENDED
   ↓
浏览器换回管理员自己的会话
```

=====================================================================
⚠️ 为什么「开始」和「结束」都要发事件
=====================================================================

** 只有「开始」**⇒ ** ** 事后能查「谁进去过」**，
** ** ** ** 但查不出「他待了多久」**。

** ⇒ ** 两个都发 **——
** ** ** 配合 `started_at` / `ended_at` **，
** ** ** ** 事后能算出时长 **。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable
from uuid import UUID, uuid4

from identity_core.impersonation import (
    ImpersonationError,
    ImpersonationRequest,
    ImpersonationSession,
)
from identity_core.security import SecurityEvent, SecurityEventType

from identity_http.identity_ports import (
    IdentitySessionRepository,
    SecurityEventRepository,
)
from identity_http.ports import UserRepository
from identity_http.use_cases import create_session

__all__ = [
    "ImpersonationContext",
    "ImpersonationRepository",
    "end_impersonation",
    "hash_impersonation_token",
    "start_impersonation",
]


@runtime_checkable
class ImpersonationRepository(Protocol):
    """冒充会话仓储。"""

    async def get(self, session_id: str) -> ImpersonationSession | None:
        """取一次冒充会话。

        Args:
            session_id: 冒充会话 ID

        Returns:
            冒充会话；不存在返回 `None`
        """
        ...

    async def save(self, session: ImpersonationSession) -> None:
        """存一次冒充会话。

        Args:
            session: 冒充会话
        """
        ...

    async def active_for(self, actor_id: str) -> ImpersonationSession | None:
        """取一个管理员**当前**的冒充会话。

        Args:
            actor_id: 管理员 user_id

        Returns:
            冒充会话；没有返回 `None`
        """
        ...


@dataclass(frozen=True, slots=True)
class ImpersonationContext:
    """冒充用例上下文。"""

    #: 冒充会话仓储。
    impersonations: ImpersonationRepository

    #: 会话仓储（** 建目标用户的会话 **）。
    sessions: IdentitySessionRepository

    #: 安全事件（** 记事件 **）。
    events: SecurityEventRepository

    #: 用户仓储（** 查目标用户存不存在 **）。
    users: UserRepository


@dataclass(frozen=True, slots=True)
class ImpersonationResult:
    """开始冒充的结果。"""

    #: 冒充会话。
    session: ImpersonationSession

    #: 目标用户的会话 token（** 明文 **，** ** 浏览器拿去用 **）。
    target_token: str


async def start_impersonation(
    context: ImpersonationContext,
    request: ImpersonationRequest,
    *,
    ip: str = "",
    user_agent: str = "",
) -> ImpersonationResult:
    """开始冒充。

    ⚠️ ** ⚠️ ⚠️ 理由是必填的 **——
    ** ** ** 「我只是想看看」**不算理由 **。

    Args:
        context: 冒充上下文
        request: 冒充申请
        ip: 客户端 IP
        user_agent: 客户端 UA

    Returns:
        冒充结果

    Raises:
        ImpersonationError: 理由不合格 / 目标用户不存在
    """
    request.validate()

    #  ** 目标用户得存在 **——
    #   ** ** 冒充一个不存在的用户**没有任何意义 **。
    try:
        target_id = UUID(request.target_id)
    except ValueError as error:
        raise ImpersonationError(
            "impersonation_target_not_found",
            "要冒充的用户不存在",
            404,
        ) from error

    target = await context.users.get(target_id)
    if target is None:
        raise ImpersonationError(
            "impersonation_target_not_found",
            "要冒充的用户不存在",
            404,
        )

    #  ** 一个人同一时间只能冒充一个 **——
    #   ** ** ** 免得**叠加起来搞不清自己是谁** **。
    existing = await context.impersonations.active_for(request.actor_id)
    if existing is not None and existing.is_active():
        raise ImpersonationError(
            "impersonation_already_active",
            "你已经在一个冒充会话里了，先结束它",
            409,
        )

    #  ** 给目标用户建一个会话 **——
    #   ** ** ** 冒充**就是**用目标用户的身份去访问 **。
    _target_session, plain_token = await create_session(
        context.sessions,
        target,
        remember=False,
        user_agent=user_agent,
        ip=ip,
    )

    session = ImpersonationSession(
        session_id=uuid4().hex,
        actor_id=request.actor_id,
        target_id=request.target_id,
        reason=request.reason.strip(),
        started_at=datetime.now(UTC),
    )
    await context.impersonations.save(session)

    #  ** ⚠️ 「开始」也要记事件 **——
    #   ** ** ** 理由**进事件 **，** ** ** 事后能查 **。
    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.IMPERSONATION_STARTED,
            account=request.target_id,
            ip=ip,
            user_agent=user_agent,
            reason=session.reason,
            metadata={
                "actor_id": request.actor_id,
                "target_id": request.target_id,
                "impersonation_session_id": session.session_id,
            },
        ),
    )

    return ImpersonationResult(session=session, target_token=plain_token)


async def end_impersonation(
    context: ImpersonationContext,
    session_id: str,
    *,
    ip: str = "",
    user_agent: str = "",
) -> ImpersonationSession:
    """结束冒充。

    ⚠️ ** 「结束」也要记事件 **——
    ** ** ** 配合 `started_at` **，** ** ** 事后能算出待了多久 **。

    Args:
        context: 冒充上下文
        session_id: 冒充会话 ID
        ip: 客户端 IP
        user_agent: 客户端 UA

    Returns:
        结束后的会话

    Raises:
        ImpersonationError: 会话不存在
    """
    session = await context.impersonations.get(session_id)
    if session is None:
        raise ImpersonationError(
            "impersonation_not_found",
            "冒充会话不存在",
            404,
        )

    ended = session.end()

    #  ** 目标用户的会话**要一起废掉 **——
    #   ** ** ** 不然**冒充结束后那个 token 还能用** **。
    await _revoke_target_session(context, ended.target_id)

    await context.impersonations.save(ended)

    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.IMPERSONATION_ENDED,
            account=ended.target_id,
            ip=ip,
            user_agent=user_agent,
            reason=ended.reason,
            metadata={
                "actor_id": ended.actor_id,
                "target_id": ended.target_id,
                "impersonation_session_id": ended.session_id,
                "duration_seconds": str(
                    int((ended.ended_at - ended.started_at).total_seconds())
                    if ended.ended_at
                    else 0
                ),
            },
        ),
    )

    return ended


async def _revoke_target_session(context: ImpersonationContext, target_id: str) -> None:
    """废掉目标用户的会话。

    ⚠️ ** 为什么 **——
    ** ** ** 冒充结束 **⇒ ** ** **「用目标身份建的会话」**必须失效 **，
    ** ** ** ** 不然**它能一直用** **。

    Args:
        context: 冒充上下文
        target_id: 目标用户 ID
    """
    await context.sessions.delete_all_for_user(target_id)


def hash_impersonation_token(token: str) -> str:
    """算 token 的哈希。

    Args:
        token: 明文 token

    Returns:
        SHA-256 哈希
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
