"""跨站会话服务 —— **「一次登录，全站通行」的落地**。

=====================================================================
这个模块干什么
=====================================================================

** 跨站换票成功后，** 每个站要建**自己的**会话 **——
** ** 不能用 identity 的会话 **（** 那是 identity 自己的 **）。

** ⇒ 所以这个模块提供三件事 **：
```
① 建站本地会话      create_site_session()
② 按 token 查会话    resolve_site_session()
③ 退出所有设备      revoke_user_sessions()
```

=====================================================================
⚠️ 为什么「落库的是哈希」
=====================================================================

** 明文 token 只在登录成功的那一刻发给浏览器 **——
** ** 数据库泄露了也拿不到可直接用的凭证 **。

** ⇒ 这跟 identity 自己的会话模型完全一致 **——
** ** 同一个套路，** 不用学新东西 **。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from uuid import uuid4

from identity_http.ports import SessionRecord, SessionRepository

__all__ = [
    "SESSION_TTL_SECONDS",
    "SessionCookie",
    "build_session_cookie",
    "create_site_session",
    "hash_session_token",
    "resolve_site_session",
    "revoke_user_sessions",
]

#: 会话有效期（秒）—— 30 天。
#:
#: ⚠️ **跟 identity 自己的会话一致 **——
#: ** 30 天，** 跟现有 `_set_session_cookie` 的 `max_age` 对齐 **。
SESSION_TTL_SECONDS = 30 * 24 * 3600

#: 会话 cookie 的名字。
#:
#: ⚠️ **不用 `scholarspace_session` **——
#: ** ** 那是 identity 自己的 **，
#: ** ** 站的本地会话要用自己的名字 **。
SESSION_COOKIE_NAME = "scholarspace_site_session"


def generate_session_token() -> str:
    """生成会话 token。

    ⚠️ **32 字节随机** —— 用 `secrets` 而不是 `random`，
       后者不是密码学安全的。

    Returns:
        URL 安全的 token
    """
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """算 token 的哈希。

    ⚠️ **落库的是哈希** —— 不是明文。

    Args:
        token: 明文 token

    Returns:
        sha256 哈希（hex）
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class SessionCookie:
    """要发给浏览器的会话 cookie。

    ⚠️ **属性跟 identity 自己的会话一致** ——
    `httponly` + `samesite=lax` + `path=/`，生产环境加 `secure`。

    ⚠️ **不设 `domain`** ——
    ** 各站独立域名 **，
    ** 设了就是「共享 cookie 域」，一个站被 XSS 了全站沦陷 **。
    """

    #: cookie 名。
    name: str
    #: cookie 值（** 明文 token **）。
    value: str
    #: 有效期（秒）—— 0 表示「会话 cookie」。
    max_age: int
    #: 是否只在 HTTPS 下发。
    secure: bool


def build_session_cookie(
    token: str,
    *,
    name: str = SESSION_COOKIE_NAME,
    max_age: int = SESSION_TTL_SECONDS,
    secure: bool = False,
) -> SessionCookie:
    """构造会话 cookie。

    Args:
        token: 明文 token
        name: cookie 名
        max_age: 有效期（秒）
        secure: 是否只在 HTTPS 下发

    Returns:
        cookie
    """
    return SessionCookie(name=name, value=token, max_age=max_age, secure=secure)


def format_set_cookie(cookie: SessionCookie) -> str:
    """拼 `Set-Cookie` 的值。

    ⚠️ **手动拼而不是用框架的 API** ——
    ** 各站框架不一样，** 但 `Set-Cookie` 的格式是标准 **。

    Args:
        cookie: cookie

    Returns:
        `Set-Cookie` 的值
    """
    parts = [
        f"{cookie.name}={cookie.value}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
    ]

    #  ** ⚠️ `max_age == 0` 是「删 cookie」**——
    #   ** ** 必须发 `Max-Age=0` **，
    #   ** ** 不然浏览器会把它当「会话 cookie」留着 **。
    if cookie.max_age >= 0:
        parts.append(f"Max-Age={cookie.max_age}")

    if cookie.secure:
        parts.append("Secure")

    return "; ".join(parts)


async def create_site_session(
    repository: SessionRepository,
    user_id: str,
    *,
    user_agent: str = "",
    ttl_seconds: int = SESSION_TTL_SECONDS,
) -> tuple[SessionRecord, str]:
    """建一个站本地会话。

    ⚠️ **明文 token 只在返回值里出现一次** ——
    ** 调用方要立刻发给浏览器，** 之后谁都拿不到了 **。

    Args:
        repository: 会话仓储
        user_id: 用户 id
        user_agent: 什么设备登的（** 审计用 **）
        ttl_seconds: 有效期（秒）

    Returns:
        (会话记录, 明文 token)
    """
    token = generate_session_token()
    now = time.time()

    record = SessionRecord(
        session_id=uuid4().hex,
        user_id=user_id,
        token_hash=hash_session_token(token),
        expires_at=now + ttl_seconds,
        created_at=now,
        user_agent=user_agent,
    )

    await repository.create(record)
    return record, token


async def resolve_site_session(
    repository: SessionRepository,
    token: str | None,
) -> SessionRecord | None:
    """按 token 找会话。

    ⚠️ **查到了还要检查过期** —— 过期的不算有效。

    Args:
        repository: 会话仓储
        token: 明文 token

    Returns:
        会话；没有或过期返回 None
    """
    if not token:
        return None

    record = await repository.get_by_token_hash(hash_session_token(token))
    if record is None:
        return None

    if record.is_expired():
        #  ** 过期了顺手删掉 **——
        #   ** 不然表里堆着一堆死会话 **。
        await repository.delete(record.session_id)
        return None

    return record


async def revoke_user_sessions(repository: SessionRepository, user_id: str) -> int:
    """删掉某个用户的全部会话。

    ⚠️ **「退出所有设备」用** ——
    ** identity 发事件，各站收到后调这个 **。

    Args:
        repository: 会话仓储
        user_id: 用户 id

    Returns:
        删掉几个
    """
    return await repository.delete_all_for_user(user_id)


def constant_time_equals(left: str, right: str) -> bool:
    """常数时间比较两个字符串。

    ⚠️ **`==` 会在第一个不同的字节就返回** ——
    ** 攻击者能靠响应时间「猜」出内容 **。

    Args:
        left: 左边
        right: 右边

    Returns:
        一样返回 True
    """
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))
