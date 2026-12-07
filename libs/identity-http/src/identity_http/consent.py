"""同意的用例 —— ** 「要不要同意」**。

=====================================================================
⚠️ 流程
=====================================================================

```
站 → identity：GET /session/authorize?client_id=...&redirect_uri=...&state=...
   ↓
identity 查 client、验 redirect_uri
   ↓
查「这个用户有没有同意过这个 client」
   ├─ 同意过（范围覆盖）→ 直接发码 → 302 回去
   ├─ 没同意过           → 记一条 ConsentRequest → 返回「要同意」
   │                          ↓
   │                    前端显示同意页（同意 / 拒绝）
   │                          ↓
   │                    POST /session/consent  { request_id, granted }
   │                          ↓
   │                    同意 → 存 ConsentGrant → 发码 → 302 回去
   │                    拒绝 → 302 回去带 error=access_denied
   └─ 会话没了           → 返回空码 → 宿主显示登录页
```

=====================================================================
⚠️ 为什么「拒绝」也要 302 回去
=====================================================================

** 站侧在等一个结果 **——
** ** ** 如果 identity 直接返回 400 **，
** ** ** 站侧**不知道发生了什么** **，
** ** ** 用户会看到「出错了」**。

** ⇒ 拒绝也 302 **——** ** 带 `error=access_denied` **，
** ** ** 站侧可以显示「你拒绝了授权」**。
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol, runtime_checkable
from urllib.parse import urlencode

from identity_core.consent import (
    DEFAULT_CONSENT_SCOPES,
    ConsentGrant,
    ConsentRequest,
)

__all__ = [
    "ConsentRepository",
    "ConsentRequestInput",
    "ConsentResult",
    "build_consent_request",
    "check_consent",
    "grant_consent",
    "revoke_consent",
]


@runtime_checkable
class ConsentRepository(Protocol):
    """同意记录仓储。"""

    async def get_grant(self, client_id: str, user_id: str) -> ConsentGrant | None:
        """取一条同意记录。

        Args:
            client_id: client
            user_id: 用户

        Returns:
            同意记录；没有返回 `None`
        """
        ...

    async def save_grant(self, grant: ConsentGrant) -> None:
        """存一条同意记录。

        Args:
            grant: 同意记录
        """
        ...

    async def put_request(self, request: ConsentRequest) -> None:
        """存一条「待同意」的请求。

        Args:
            request: 请求
        """
        ...

    async def take_request(self, request_id: str) -> ConsentRequest | None:
        """取并删除一条「待同意」的请求。

        ⚠️ ** ** 取走就没了 **——** ** 保证「一次性」**。

        Args:
            request_id: 请求 ID

        Returns:
            请求；不存在返回 `None`
        """
        ...

    async def revoke(self, client_id: str, user_id: str) -> bool:
        """撤回同意。

        Args:
            client_id: client
            user_id: 用户

        Returns:
            真的撤回了返回 `True`
        """
        ...

    async def list_all_grants(self) -> tuple[ConsentGrant, ...]:
        """列出**全部**同意记录。

        ⚠️ ** 为什么单独加这个 **——
        ** ** ** ** ** 「查同意记录」**是管理面板的功能 **，
        ** ** * ** ** 它要**跨用户**看 **。

        Returns:
            全部同意记录
        """
        ...


@dataclass(frozen=True, slots=True)
class ConsentResult:
    """一次「要不要同意」的结论。

    ⚠️ ** 要区分「不用问」和「要问」**——
    ** ** 「还没同意」**不等于**「不能访问」**。
    """

    #: 需不需要用户点同意。
    needs_consent: bool

    #: 待同意的请求（** `needs_consent` 为真时才有 **）。
    request: ConsentRequest | None = None

    #: 已有的同意记录（** 不用问时才有 **）。
    grant: ConsentGrant | None = None


@dataclass(frozen=True, slots=True)
class ConsentRequestInput:
    """造「待同意」请求的输入。

    ⚠️ ** 为什么要打包 **——
    ** ** 参数超过 5 个 ruff 会报 `PLR0913` **，
    ** ** 而且「一堆散参数」根本记不住谁是谁 **。
    """

    #: client。
    client_id: str

    #: 用户。
    user_id: str

    #: 回调地址。
    redirect_uri: str

    #: 站带的状态。
    state: str = ""

    #: client 名字 —— ** 显示给用户看 **。
    client_name: str = ""

    #: client 描述。
    client_description: str = ""

    #: 申请的范围。
    scopes: tuple[str, ...] = DEFAULT_CONSENT_SCOPES


def build_consent_request(data: ConsentRequestInput) -> ConsentRequest:
    """造一条「待同意」的请求。

    Args:
        data: 输入

    Returns:
        请求
    """
    return ConsentRequest(
        request_id=secrets.token_urlsafe(32),
        client_id=data.client_id,
        user_id=data.user_id,
        scopes=data.scopes,
        redirect_uri=data.redirect_uri,
        state=data.state,
        client_name=data.client_name,
        client_description=data.client_description,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )


async def check_consent(
    repository: ConsentRepository,
    *,
    client_id: str,
    user_id: str,
    scopes: tuple[str, ...] = DEFAULT_CONSENT_SCOPES,
) -> ConsentResult:
    """查「这个用户同不同意这个 client」。

    ⚠️ ** ⚠️ 增量同意 **——
    ** ** ** 已经同意过 `profile` **，
    ** ** ** 再申请 `profile` **⇒ ** ** 不用再问 **；
    ** ** ** 申请 `profile + email` **，** ** ** 只同意过 `profile` **⇒ ** ** ** 要再问一次 **。

    Args:
        repository: 仓储
        client_id: client
        user_id: 用户
        scopes: 申请的范围

    Returns:
        结论
    """
    grant = await repository.get_grant(client_id, user_id)
    if grant is not None and grant.covers(scopes):
        return ConsentResult(needs_consent=False, grant=grant)
    return ConsentResult(needs_consent=True)


async def grant_consent(
    repository: ConsentRepository,
    *,
    request_id: str,
    granted: bool,
    scopes: tuple[str, ...] | None = None,
) -> ConsentRequest:
    """处理用户的同意 / 拒绝。

    ⚠️ ** 拒绝 **⇒ ** ** **不存同意记录 **，
    ** ** ** 但**请求也没了** **（** 一次性 **）。

    Args:
        repository: 仓储
        request_id: 请求 ID
        granted: 用户点了同意吗
        scopes: 同意的范围（** 不给就用请求里的 **）

    Returns:
        原请求（** 用来决定往哪跳 **）

    Raises:
        ValueError: 请求不存在 / 已过期
    """
    request = await repository.take_request(request_id)
    if request is None:
        raise ValueError("同意请求不存在或已用过")
    if request.is_expired():
        raise ValueError("同意请求已过期")

    if granted:
        await repository.save_grant(
            ConsentGrant(
                client_id=request.client_id,
                user_id=request.user_id,
                scopes=scopes if scopes is not None else request.scopes,
            ),
        )

    return request


async def revoke_consent(
    repository: ConsentRepository,
    *,
    client_id: str,
    user_id: str,
) -> bool:
    """撤回同意。

    Args:
        repository: 仓储
        client_id: client
        user_id: 用户

    Returns:
        真的撤回了返回 `True`
    """
    return await repository.revoke(client_id, user_id)


def build_consent_redirect(
    *,
    redirect_uri: str,
    state: str,
    error: str = "",
    code: str = "",
) -> str:
    """造「同意页结束后跳回去」的地址。

    ⚠️ ** 拒绝也跳回去 **——
    ** ** ** 站侧在等一个结果 **，
    ** ** ** 直接 400 的话用户只看到「出错了」**。

    Args:
        redirect_uri: 回调地址
        state: 站带的状态
        error: 错误码（** 拒绝时填 **）
        code: 授权码（** 同意时填 **）

    Returns:
        完整地址
    """
    params: dict[str, str] = {}
    if error:
        params["error"] = error
    if code:
        params["code"] = code
    if state:
        params["state"] = state
    if not params:
        return redirect_uri
    separator = "&" if "?" in redirect_uri else "?"
    return f"{redirect_uri}{separator}{urlencode(params)}"
