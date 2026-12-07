"""跨站授权 —— **「一次登录，全站通行」的凭证**。

=====================================================================
为什么需要这一层
=====================================================================

** 用户的要求 **——
> 「每个子项目都能单独拉出来用，但聚合起来一起用还没什么差异」

** 「无差异」的第一环是「身份统一」** ——
** 用户在 identity 登录一次，** 在 paper / slides / community 都该是同一个人 **。

** 问题 **——
** 各站独立部署 ⇒ 独立域名 ⇒ 独立 cookie **——
** identity 的 cookie，paper 站读不到 **。

** 解法（业界标准）** ——
```
用户要进 paper 站
   ↓
paper 站发现没登录 → 跳 identity 的 /session/authorize
   ↓
identity：「你是我认识的登录状态吗？」
   ├─ 是 → 直接发一张一次性过站票（code）→ 跳回 paper
   └─ 否 → 显示登录页 → 登录完 → 发 code → 跳回 paper
   ↓
paper 站拿 code 换一张「paper 站自己的会话」
```

=====================================================================
为什么不用 JWT
=====================================================================

** 现有会话模型已经明确选过 opaque（** 见 `domain/identity.py` **）**：
- ** JWT 没法立刻撤销 **——** 用户「退出所有设备」做不到 **；
- ** 会话要能被审计 **（** 谁在哪台设备上登的 **），** JWT 做不到 **；
- ** Cookie 要能立即失效 **——** 账号被停用时 **。

** ⇒ 跨站也用同一套思路 **——
** identity 发的是**一次性授权码**（** 不是长期凭证 **），
** 各站换到的是**自己的**会话 **。

=====================================================================
授权码（Authorization Code）是什么
=====================================================================

** 一张「过站票」** —— ** 只能用一次 **，** 10 分钟内有效 **。

** 为什么「一次性」** ——
** code 是一次性的 **，** 用过即删 **，
** 这样即使 code 泄漏了，攻击者也只能用一次 **（** 而且我们已经发出去了 **）。

** 为什么「10 分钟」** ——
** 跟现有的 OAuth state 一致 **（** `OAuthState` 也是 10 分钟 **）**。
** 用户从点「登录」到完成换票，** 正常不会超过一分钟 **。

=====================================================================
redirect_uri 为什么必须精确匹配
=====================================================================

** 这是整个方案最关键的安全点 **。

** 危险的样子 **：
```python
#  ❌ 错误 —— startswith 会放行这个：
allowed = "https://paper.scholarspace.com"
evil    = "https://paper.scholarspace.com.evil.com/auth/callback"
#                      ↑ startswith 通过了！攻击者把 code 换到了自己的服务器
```

** ⇒ 必须是**精确匹配**（** 全等 **）**。
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

__all__ = [
    "AUTHORIZATION_CODE_TTL",
    "AuthorizationCode",
    "ClientRegistration",
    "generate_authorization_code",
]


#: 授权码的有效期（秒）—— 10 分钟。
#:
#: ** 跟现有 OAuth state 的时效一致 **——
#: ** 用户从点「登录」到完成换票，正常不会超过一分钟 **。
AUTHORIZATION_CODE_TTL = 10 * 60


@dataclass(frozen=True, slots=True)
class ClientRegistration:
    """一个「站」的注册信息。

    ** 谁可以来换票 **——
    ** 只有注册过的站 **，** 且 client_secret 对得上 **。

    ** redirect_uris 是白名单 **——
    ** ** 精确匹配，不是前缀匹配 **。
    """

    #: 站的 client id —— ** 站自己的标识 **（** 比如 `paper` **）。
    client_id: str
    #: 站的 client secret —— ** 只在站的服务端用 **。
    client_secret: str
    #: 允许的回调地址 —— ** 精确匹配 **。
    redirect_uris: tuple[str, ...]
    #: 站的名字（** 审计用 **）。
    display_name: str = ""

    def allows_redirect(self, redirect_uri: str) -> bool:
        """这个回调地址在不在白名单里。

        ** ⚠️ 必须全等 **——
        ** `startswith` 会让 `https://paper.scholarspace.com.evil.com` 通过 **。

        Args:
            redirect_uri: 待校验的回调地址

        Returns:
            在白名单里返回 `True`
        """
        return redirect_uri in self.redirect_uris


@dataclass(frozen=True, slots=True)
class AuthorizationCode:
    """跨站授权码 —— ** 一次性过站票 **。

    ** 一次性 **——** 用过即删 **（** 由仓储的 `take()` 保证 **）。
    """

    #: 授权码本身。
    code: str
    #: 哪个站申请的。
    client_id: str
    #: 回调地址 —— ** 换票时要再对一次 **。
    redirect_uri: str
    #: 站自己生成的 state —— ** 原样带回，防 CSRF **。
    state: str = ""
    #: 用户 id —— ** 换票时直接给站 **。
    user_id: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(UTC) + timedelta(seconds=AUTHORIZATION_CODE_TTL)
    )

    def is_expired(self, now: datetime | None = None) -> bool:
        """判断授权码是否过期。

        Args:
            now: 当前时间（** 默认取现在 **）

        Returns:
            已过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at


def generate_authorization_code() -> str:
    """生成授权码。

    ** 32 字节随机 **——** 跟会话 token 一样 **。
    ** 用 `secrets` 而不是 `random` **——** 后者不是密码学安全的 **。

    Returns:
        URL 安全的授权码
    """
    return secrets.token_urlsafe(32)
