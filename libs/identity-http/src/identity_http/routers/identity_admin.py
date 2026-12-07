"""管理面板的后端 —— ** identity 侧的那三块 **。

=====================================================================
⚠️ 四种权限各归其位
=====================================================================

| 干什么 | 在哪 | 为什么 |
|---|---|---|
| ** 管角色 ** | ** 组装仓 **（** auth **）** | ** ADR-0017 **——** ** 角色**是「你能做什么」** |
| ** 管账号 ** | ** ** identity **（** 这里 **）** | ** ** ** ** 账号**是「你是谁」** |
| ** 查审计 ** | ** ** identity **（** 这里 **）** | ** ** ** ** 安全事件**是身份侧的事实 ** |
| ** 查同意记录 ** | ** ** identity **（** 这里 **）** | ** ** * ** 同意**是「你允许了什么」** |

** ⇒ ** ** 角色**去组装仓 **，
** ** * ** ** 这三样**留在这儿 **。

=====================================================================
⚠️ ⚠️ ⚠️ 这个端点怎么鉴权
=====================================================================

** ** 网关签名 **（** `X-Scholar-*` 那套 **）**——
** ** * ** ** identity 仓**和组装仓**不能互相 import Python 包 **，
** ** * * ** 所以**签名协议**复制了一遍 **（** 只有几行 **）。

** ⇒ ** ** 只有组装仓**能调这些端点 **——
** ** * * ** ** 浏览器**直接调**会被挡掉 **。

=====================================================================
⚠️ ⚠️ ⚠️ 为什么「查审计」在 identity 而不在组装仓
=====================================================================

** 组装仓也有审计 **（** `AdminAction` **）——
** ** * ** ** 但那是**「管理员做了什么」**。

** 而这里的**安全事件 **（** `SecurityEvent` **）**是**「账号发生了什么」**：
** ** * * ** 登录失败、密码重置、** MFA 绑定 **、** 冒充 **……

** ⇒ ** 两本账 **，** ** ** ** 各查各的 **。
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from identity_http.admin_gateway import require_gateway_headers
from identity_http.composition import build_identity_context
from identity_http.gateway import GatewayHeaders

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

#: 允许的 CORS 来源（** 跟主 app 一致 **）。
_ALLOWED_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


class AdminUserResponse(BaseModel):
    """账号的列表项。"""

    model_config = ConfigDict(extra="forbid")

    #: 用户 ID。
    user_id: str = Field(description="用户 ID")

    #: 邮箱。
    email: str = Field(default="", description="邮箱")

    #: 昵称。
    display_name: str = Field(default="", description="昵称")

    #: 邮箱验证了吗。
    email_verified: bool = Field(default=False, description="邮箱是否已验证")

    #: 账号是不是活跃的。
    is_active: bool = Field(default=True, description="账号是否活跃")

    #: 注册时间。
    created_at: str = Field(default="", description="注册时间")


class AdminAuditEventResponse(BaseModel):
    """一条安全事件。"""

    model_config = ConfigDict(extra="forbid")

    #: 事件 ID。
    event_id: str = Field(description="事件 ID")

    #: 事件类型。
    event_type: str = Field(description="事件类型")

    #: 什么时候发生的。
    occurred_at: str = Field(description="发生时间")

    #: 涉及哪个账号。
    account: str = Field(default="", description="账号")

    #: 来源 IP。
    ip: str = Field(default="", description="来源 IP")

    #: 为什么。
    reason: str = Field(default="", description="原因")

    #: 附加信息。
    metadata: dict[str, str] = Field(default_factory=dict, description="附加信息")


class AdminAuditListResponse(BaseModel):
    """安全事件的列表。"""

    model_config = ConfigDict(extra="forbid")

    #: 事件。
    items: list[AdminAuditEventResponse] = Field(default_factory=list, description="事件")

    #: 一共多少条。
    total: int = Field(default=0, description="总数")

    #: 还有更多吗。
    has_more: bool = Field(default=False, description="还有更多")


class AdminConsentResponse(BaseModel):
    """一条同意记录。"""

    model_config = ConfigDict(extra="forbid")

    #: 哪个站。
    client_id: str = Field(description="客户端 ID")

    #: 哪个用户。
    user_id: str = Field(description="用户 ID")

    #: 同意了什么范围。
    scopes: list[str] = Field(default_factory=list, description="同意的范围")

    #: 什么时候同意的。
    granted_at: str = Field(default="", description="同意时间")

    #: 撤销了吗。
    revoked_at: str = Field(default="", description="撤销时间")


class AdminConsentListResponse(BaseModel):
    """同意记录的列表。"""

    model_config = ConfigDict(extra="forbid")

    #: 记录。
    items: list[AdminConsentResponse] = Field(default_factory=list, description="记录")

    #: 一共多少条。
    total: int = Field(default=0, description="总数")


def get_identity_context_dep() -> Any:
    """拿身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


def _verify_gateway(
    gateway: Annotated[GatewayHeaders, Depends(require_gateway_headers)],
) -> GatewayHeaders:
    """验网关签名。

    ⚠️ ** 只认**组装仓**的调用 **——
    ** ** * ** ** 浏览器**直接调**会被挡掉 **。

    Args:
        gateway: 网关头

    Returns:
        验过的网关头
    """
    return gateway


def _to_iso(value: datetime | None) -> str:
    """转成 ISO 字符串。

    Args:
        value: 时间

    Returns:
        ISO 字符串；** 没值就是空串 **
    """
    return value.isoformat() if value is not None else ""


@router.get("/users", response_model=list[AdminUserResponse])
async def list_users_endpoint(
    gateway: Annotated[GatewayHeaders, Depends(_verify_gateway)],
    context: Annotated[Any, Depends(get_identity_context_dep)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AdminUserResponse]:
    """列账号 —— ** 「管账号」**。

    ⚠️ ** 只回**账号状态 **——
    ** ** * ** ** 不回**密码哈希、凭证、token **。

    Args:
        gateway: 已验签的网关头
        context: 身份上下文
        limit: 一页多少条
        offset: 跳过多少条

    Returns:
        账号列表
    """
    del gateway

    users = await context.users.list_all()
    page = users[offset : offset + limit]

    return [
        AdminUserResponse(
            user_id=str(user.user_id),
            email=(user.email.value if user.email else ""),
            display_name=(user.display_name or ""),
            email_verified=user.has_verified_email,
            is_active=user.is_active,
            created_at=_to_iso(user.created_at),
        )
        for user in page
    ]


@router.get("/users/{user_id}", response_model=AdminUserResponse)
async def get_user_endpoint(
    user_id: UUID,
    gateway: Annotated[GatewayHeaders, Depends(_verify_gateway)],
    context: Annotated[Any, Depends(get_identity_context_dep)],
) -> AdminUserResponse:
    """查一个账号。

    Args:
        user_id: 用户 ID
        gateway: 已验签的网关头
        context: 身份上下文

    Returns:
        账号

    Raises:
        HTTPException: 用户不存在
    """
    del gateway

    user = await context.users.get(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "user_not_found", "message": "用户不存在"},
        )

    return AdminUserResponse(
        user_id=str(user.user_id),
        email=(user.email.value if user.email else ""),
        display_name=(user.display_name or ""),
        email_verified=user.has_verified_email,
        is_active=user.is_active,
        created_at=_to_iso(user.created_at),
    )


@router.get("/audit", response_model=AdminAuditListResponse)
async def list_audit_endpoint(
    gateway: Annotated[GatewayHeaders, Depends(_verify_gateway)],
    context: Annotated[Any, Depends(get_identity_context_dep)],
    event_type: Annotated[str, Query(max_length=64)] = "",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminAuditListResponse:
    """查安全事件 —— ** 「查审计」**。

    ⚠️ ** ⚠️ ⚠️ 这是**身份侧**的账 **——
    ** ** * ** ** 「登录失败、密码重置、MFA、冒充」**在这儿 **；
    ** ** * * ** ** 「管理员做了什么」**在组装仓 **。

    Args:
        gateway: 已验签的网关头
        context: 身份上下文
        event_type: 只看这个类型（** 空就是全部 **）
        limit: 一页多少条
        offset: 跳过多少条

    Returns:
        事件列表
    """
    del gateway

    events = await context.events.list_all()

    if event_type:
        events = tuple(e for e in events if str(e.event_type) == event_type)

    #  ** 新的在前 **——** ** ** ** 审计**看的是「最近发生了什么」**。
    ordered = sorted(events, key=lambda e: e.occurred_at, reverse=True)
    page = ordered[offset : offset + limit]

    return AdminAuditListResponse(
        items=[
            AdminAuditEventResponse(
                event_id=e.event_id,
                event_type=str(e.event_type),
                occurred_at=_to_iso(e.occurred_at),
                account=e.account,
                ip=e.ip,
                reason=e.reason,
                metadata=dict(e.metadata),
            )
            for e in page
        ],
        total=len(ordered),
        has_more=(offset + len(page)) < len(ordered),
    )


@router.get("/consents", response_model=AdminConsentListResponse)
async def list_consents_endpoint(
    gateway: Annotated[GatewayHeaders, Depends(_verify_gateway)],
    context: Annotated[Any, Depends(get_identity_context_dep)],
    user_id: Annotated[str, Query(max_length=64)] = "",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminConsentListResponse:
    """查同意记录 —— ** 「查同意记录」**。

    ⚠️ ** 这就是**「用户让哪个站知道我是谁」**的账 **。

    Args:
        gateway: 已验签的网关头
        context: 身份上下文
        user_id: 只看这个用户的（** 空就是全部 **）
        limit: 一页多少条
        offset: 跳过多少条

    Returns:
        同意记录
    """
    del gateway

    grants = await context.consents.list_all_grants()
    if user_id:
        grants = tuple(g for g in grants if g.user_id == user_id)

    ordered = sorted(grants, key=lambda g: g.granted_at, reverse=True)
    page = ordered[offset : offset + limit]

    return AdminConsentListResponse(
        items=[
            AdminConsentResponse(
                client_id=g.client_id,
                user_id=g.user_id,
                scopes=list(g.scopes),
                granted_at=_to_iso(g.granted_at),
                revoked_at=_to_iso(g.revoked_at),
            )
            for g in page
        ],
        total=len(ordered),
    )


__all__ = [
    "AdminAuditEventResponse",
    "AdminAuditListResponse",
    "AdminConsentListResponse",
    "AdminConsentResponse",
    "AdminUserResponse",
    "get_identity_context_dep",
    "router",
]
