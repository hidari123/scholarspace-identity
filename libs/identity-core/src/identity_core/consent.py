"""授权同意 —— ** Consent **。

=====================================================================
⚠️ 为什么需要「同意」
=====================================================================

** 现在跨站换票的流程是**：
```
用户已登录 → identity **直接发码** → 站拿到用户身份
```

** ⚠️ 问题 **——
** ** 「用户登录了 identity」**不等于**
** ** 「用户同意让这个站知道我是谁」**。

** ⇒ 第一次授权某个站 **⇒ ** **要问用户 **：
- ** ** 「论文库 想访问你的身份」**；
- ** ** 「同意 / 拒绝」**。

** ⇒ 同意之后 **⇒ ** ** 直接发码 **，** 不再问 **。

=====================================================================
⚠️ authentik 的模型
=====================================================================

> 「Consent = an explicit grant of a client to access the user.
> ** Scopes define **what** the client can access.」

** ⇒ 两个概念 **：
- ** ** 同意记录 **（** 同意过 **）；
- ** ** 范围 **（** 同意什么 **）。

=====================================================================
⚠️ 为什么范围要能撤销
=====================================================================

** 用户随时可以撤回同意 **——
** ** ** 「我不再让这个站访问我的身份」**。

** ⇒ 同意记录带 `revoked_at` **——
** ** ** 撤回**不等于删掉**（** 审计要留痕 **）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

__all__ = [
    "DEFAULT_CONSENT_SCOPES",
    "ConsentGrant",
    "ConsentRequest",
    "ConsentScope",
]


class ConsentScope:
    """可同意的范围。

    ⚠️ ** 为什么是字符串而不是枚举 **——
    ** ** ** 范围是「注册表」里定义的 **，
    ** ** ** 各站要什么**由各站自己声明 **，
    ** ** ** 后端不该硬编码 **。
    """

    #: 读身份（** 名字 / 邮箱 **）。
    PROFILE = "profile"
    #: 读邮箱。
    EMAIL = "email"
    #: 读角色（** 能不能用某个应用 **）。
    ROLES = "roles"


#: 默认请求的范围 —— ** 跟 OAuth 的标准对齐 **。
DEFAULT_CONSENT_SCOPES: tuple[str, ...] = (
    ConsentScope.PROFILE,
    ConsentScope.EMAIL,
)


@dataclass(frozen=True, slots=True)
class ConsentRequest:
    """一次「要不要同意」的请求。

    ⚠️ ** 是一次性的 **——
    ** ** ** 用户点了同意 **，
    ** ** ** 这条请求就没用了 **。
    """

    #: 请求 ID —— ** 也当 challenge 用 **。
    request_id: str

    #: 申请授权的 client。
    client_id: str

    #: 发起授权的用户。
    user_id: str

    #: 申请的范围。
    scopes: tuple[str, ...] = DEFAULT_CONSENT_SCOPES

    #: 回调地址 —— ** 用户同意后回到哪 **。
    redirect_uri: str = ""

    #: 站自己带的状态 —— ** 原样带回去 **。
    state: str = ""

    #: 客户端的名字 —— ** 显示给用户看 **。
    client_name: str = ""

    #: 客户端的描述。
    client_description: str = ""

    #: 有效期 —— ** ** 用户过一会儿才点同意 **，
    #: ** ** 但也不能**放太久 **。
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(UTC).replace(microsecond=0),
    )

    def is_expired(self) -> bool:
        """过期了吗。

        ⚠️ ** 过期了 **⇒ ** ** 重新发起 **。

        Returns:
            过期返回 `True`
        """
        return datetime.now(UTC) > self.expires_at


@dataclass(frozen=True, slots=True)
class ConsentGrant:
    """一条「同意」记录。

    ⚠️ ** 撤回**不等于删除 **——
    ** ** ** 审计要留痕 **。
    """

    #: client。
    client_id: str

    #: 用户。
    user_id: str

    #: 同意的范围。
    scopes: tuple[str, ...] = DEFAULT_CONSENT_SCOPES

    #: 同意时间。
    granted_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    #: 撤回时间 —— ** ** 没撤回就是 `None` **。
    revoked_at: datetime | None = None

    def is_active(self) -> bool:
        """还生效吗。

        Returns:
            生效返回 `True`
        """
        return self.revoked_at is None

    def covers(self, scopes: tuple[str, ...]) -> bool:
        """已同意的范围**覆盖**申请的范围吗。

        ⚠️ ** 这是「增量同意」的关键 **——
        ** ** 已经同意过 `profile` **，
        ** ** ** 再申请 `profile` **⇒ ** ** 不用再问 **。

        Args:
            scopes: 申请的范围

        Returns:
            覆盖返回 `True`
        """
        if not self.is_active():
            return False
        return set(scopes).issubset(set(self.scopes))
