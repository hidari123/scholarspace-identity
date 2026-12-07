"""跨站授权用例 —— **「一次登录，全站通行」**。

=====================================================================
三个用例
=====================================================================

| 用例 | 干什么 |
|---|---|
| `authorize_cross_site` | ** 站申请一张过站票 **（** identity 已有登录态就直接发 **）|
| `exchange_authorization_code` | ** 站拿票换用户身份 ** |
| `verify_site_session` | ** 站校验自己本地的会话 **（** 备用 **）|

=====================================================================
授权码的两段式
=====================================================================

```
① 站 → identity：GET /session/authorize?redirect_uri=...&state=...&client_id=...
   ↓
   identity 检查自己有没有登录态
   ├─ 有 → 302 到 redirect_uri?code=xxx&state=xxx
   └─ 没 → 显示登录页（登录完再走上面那条）

② 站 → identity：POST /session/exchange
   { code, state, client_id, client_secret, redirect_uri }
   ↓
   identity 验四件事：
     ① code 存在且没被用过（取出即删）
     ② code 没过期
     ③ client_secret 对得上
     ④ redirect_uri 在白名单里（** 精确匹配 **）
   ↓
   返回 { user_id, display_name, email, roles }
```

** ⇒ 「code 取出即删」是防重放的关键 **——
** 即使 code 泄漏了，** 攻击者也只能用一次 **。
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from urllib.parse import urlencode
from uuid import UUID

from identity_core.cross_site import (
    AuthorizationCode,
    generate_authorization_code,
)
from identity_core.sessions import Session

from identity_http.consent import (
    ConsentRequestInput,
    build_consent_request,
    check_consent,
)
from identity_http.cross_site_ports import CrossSiteContext
from identity_http.identity_ports import IdentitySessionRepository, UserRepository

__all__ = [
    "AuthorizeRequest",
    "CrossSiteError",
    "ExchangeRequest",
    "SessionGrant",
    "VerifyRequest",
    "authorize_cross_site",
    "exchange_authorization_code",
    "verify_site_session",
]


class CrossSiteError(Exception):
    """跨站授权的失败。

    ** 带 `code` **—— 接口层把它变成 HTTP 响应。
    """

    def __init__(self, code: str, message: str = "", status_code: int = 400) -> None:
        """记录错误码、说明和 HTTP 状态码。

        Args:
            code: 错误码（** 跨端契约 **）
            message: 说明（** 给日志看，不给用户看 **）
            status_code: HTTP 状态码
        """
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class AuthorizeRequest:
    """站申请过站票的请求。

    ** 打包成对象而不是一串参数 **——
    ** 超过 5 个参数 Ruff 会报 `PLR0913` **。
    """

    #: 站的 client id。
    client_id: str
    #: 回调地址 —— ** 要在白名单里 **。
    redirect_uri: str
    #: 站生成的 state —— ** 原样带回，防 CSRF **。
    state: str = ""
    #: identity 自己的会话 token —— ** 浏览器带来的，** 可能没有 **。
    session_token: str | None = None


@dataclass(frozen=True, slots=True)
class ExchangeRequest:
    """换票请求。

    ** 打包成对象而不是一串参数 **——
    ** 超过 5 个参数 Ruff 会报 `PLR0913` **，
    ** 而且** 参数一多就容易传错顺序 **。
    """

    #: 站申请的授权码。
    code: str
    #: 站的 client id。
    client_id: str
    #: 站的 client secret。
    client_secret: str
    #: 回调地址 —— ** 要跟申请时一致 **。
    redirect_uri: str
    #: 站自己生成的 state —— ** 原样带回 **。
    state: str = ""


@dataclass(frozen=True, slots=True)
class VerifyRequest:
    """校验请求。

    ** 打包成对象而不是一串参数 **——
    ** 超过 5 个参数 Ruff 会报 `PLR0913` **。
    """

    #: 站的 client id。
    client_id: str
    #: 站的 client secret。
    client_secret: str
    #: 要校验的用户 id。
    user_id: str


@dataclass(frozen=True, slots=True)
class SessionGrant:
    """换票成功的结果 —— ** 站拿去建自己的会话 **。

    ** ⚠️ 不含 token **——
    ** ** token 由站自己生成、自己存 **。
    ** ** identity 只负责告诉站「这是谁」 **。
    """

    #: 用户 id。
    user_id: str
    #: 昵称。
    display_name: str = ""
    #: 邮箱。
    email: str = ""
    #: 角色列表。
    roles: tuple[str, ...] = ()
    #: 授权码还能用多久（秒）—— ** 站可以据此决定本地会话的有效期 **。
    expires_in: int = 0


@dataclass(frozen=True, slots=True)
class AuthorizeResult:
    """授权的结果。

    ** 两种情况 **——
    - ** `authorization_code` 有值 **→ ** 直接跳回去 **；
    - ** `authorization_code` 是空串 **→ ** ** 要显示登录页 **。
    """

    #: 授权码（** 空串 = 要显示登录页 **）。
    authorization_code: str
    #: 跳转地址（** identity 拼好的 **）。
    redirect_url: str
    #: 站自己的 state —— ** 原样带回 **。
    state: str = ""

    #: ⚠️ ** 要用户点同意时的请求 ID **——
    #: ** 空串 = 不用问 **。
    consent_request_id: str = ""

    #: ⚠️ ** 要不要显示同意页 **——
    #: ** 字符串形式 **（** 跟 `mfa_required` 一个套路 **）。
    consent_required: str = ""


def _build_redirect(redirect_uri: str, code: str, state: str) -> str:
    """拼回调地址。

    ** ⚠️ `state` 要原样带回 **——
    ** 站用它比对，** 防 CSRF **。

    Args:
        redirect_uri: 回调地址（** 已过白名单 **）
        code: 授权码
        state: 站生成的 state

    Returns:
        完整的回调地址
    """
    params = {"code": code}
    if state:
        params["state"] = state
    separator = "&" if "?" in redirect_uri else "?"
    return f"{redirect_uri}{separator}{urlencode(params)}"


async def authorize_cross_site(
    context: CrossSiteContext,
    sessions: IdentitySessionRepository,
    request: AuthorizeRequest,
) -> AuthorizeResult:
    """站申请一张过站票。

    ** 流程 **——
    ```
    ① 查 client —— 没注册就 400
    ② 查 redirect_uri —— 不在白名单就 400（** 精确匹配 **）
    ③ 看 identity 自己有没有登录态
       ├─ 有 → 发码 → 302 回去
       └─ 没 → 返回空码 → 宿主显示登录页
    ```

    Args:
        context: 跨站上下文
        sessions: 会话仓储（** 查 identity 自己的登录态 **）
        request: 申请请求

    Returns:
        授权结果

    Raises:
        CrossSiteError: client 没注册 / redirect_uri 不在白名单 / 会话已失效
    """
    client = await context.clients.get(request.client_id)
    if client is None:
        raise CrossSiteError(
            "unknown_client",
            f"未注册的 client：{request.client_id}",
            400,
        )

    #  ** ⚠️ redirect_uri 必须精确匹配 **——
    #   ** 白名单在 client 注册时就定死了 **。
    if not client.allows_redirect(request.redirect_uri):
        raise CrossSiteError(
            "invalid_redirect_uri",
            f"回调地址不在白名单里：{request.redirect_uri}",
            400,
        )

    #  ** identity 自己有登录态吗 **——
    if not request.session_token:
        return AuthorizeResult(
            authorization_code="",
            redirect_url="",
            state=request.state,
        )

    session = await _find_session(sessions, request.session_token)
    if session is None or session.is_expired():
        #  ** 会话没了 = 没登录 **——
        #   ** 不是错误 **，** 是「请登录」 **。
        return AuthorizeResult(
            authorization_code="",
            redirect_url="",
            state=request.state,
        )

    #  ⚠️ ⚠️ ⚠️ 同意检查 ⚠⚠️ ⚠═
    #   ** 「用户登录了 identity」**不等于**
    #   ** 「用户同意让这个站知道我是谁」**。
    #   ** ⇒ 第一次授权某个站 **⇒ ** **要问用户 **。
    consent = await check_consent(
        context.consent,
        client_id=request.client_id,
        user_id=str(session.user_id),
    )
    if consent.needs_consent:
        #  ** 记一条「待同意」的请求 **。
        consent_request = build_consent_request(
            ConsentRequestInput(
                client_id=request.client_id,
                user_id=str(session.user_id),
                redirect_uri=request.redirect_uri,
                state=request.state,
                client_name=client.display_name,
            ),
        )
        await context.consent.put_request(consent_request)
        return AuthorizeResult(
            authorization_code="",
            redirect_url="",
            state=request.state,
            consent_request_id=consent_request.request_id,
            consent_required="true",
        )

    code = generate_authorization_code()
    await context.authorization_codes.put(
        AuthorizationCode(
            code=code,
            client_id=request.client_id,
            redirect_uri=request.redirect_uri,
            state=request.state,
            user_id=str(session.user_id),
        )
    )

    return AuthorizeResult(
        authorization_code=code,
        redirect_url=_build_redirect(request.redirect_uri, code, request.state),
        state=request.state,
    )


async def _find_session(sessions: IdentitySessionRepository, token: str) -> Session | None:
    """按 token 找会话。

    ** ⚠️ 落库的是哈希 **——
    ** ** 这里也要先哈希再查 **。

    Args:
        sessions: 会话仓储
        token: 明文 token

    Returns:
        会话；不存在返回 `None`
    """
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return await sessions.get_by_token_hash(token_hash)


async def exchange_authorization_code(
    context: CrossSiteContext,
    users: UserRepository,
    request: ExchangeRequest,
) -> SessionGrant:
    """站拿授权码换用户身份。

    ** 验四件事 **——
    ```
    ① code 存在且没被用过（** 取出即删 **）
    ② code 没过期
    ③ client_secret 对得上
    ④ redirect_uri 在白名单里（** 精确匹配 **）
    ```

    ** ⚠️ 顺序很重要 **——
    ** ** 先验 secret，再取 code **——
    ** ** 不然攻击者能拿别人的 code 来「试探」 **。

    Args:
        context: 跨站上下文
        users: 用户仓储（** 换票时要把「用户是谁」一起给站 **）
        request: 换票请求

    Returns:
        授权结果

    Raises:
        CrossSiteError: client 没注册 / secret 不对 / code 无效或过期 / redirect 不匹配
    """
    client = await context.clients.get(request.client_id)
    if client is None:
        raise CrossSiteError(
            "unknown_client",
            f"未注册的 client：{request.client_id}",
            400,
        )

    #  ** ⚠️ 先验 secret **——
    #   ** 用常数时间比较 **（** 防时序攻击 **）。
    if not await context.clients.verify_secret(request.client_id, request.client_secret):
        raise CrossSiteError(
            "invalid_client_secret",
            "client secret 不对",
            401,
        )

    #  ** 「取出即删」**——
    #   ** 同一个 code 只能用一次 **。
    code = await context.authorization_codes.take(request.code)
    if code is None:
        raise CrossSiteError(
            "invalid_authorization_code",
            "授权码无效或已被使用",
            400,
        )

    if code.is_expired():
        raise CrossSiteError(
            "authorization_code_expired",
            "授权码已过期",
            400,
        )

    #  ** 授权码是某个 client 申请的 **——
    #   ** 别的 client 不能拿它来换 **。
    if code.client_id != request.client_id:
        raise CrossSiteError(
            "authorization_code_mismatch",
            "授权码不属于该 client",
            400,
        )

    #  ** ⚠️ redirect_uri 要跟申请时一致 **——
    #   ** 而且要在白名单里 **。
    if code.redirect_uri != request.redirect_uri:
        raise CrossSiteError(
            "invalid_redirect_uri",
            "回调地址跟申请时不一致",
            400,
        )

    if not client.allows_redirect(request.redirect_uri):
        raise CrossSiteError(
            "invalid_redirect_uri",
            f"回调地址不在白名单里：{request.redirect_uri}",
            400,
        )

    #  ** state 要对得上 **——
    #   ** 防止「攻击者把自己的 code 塞给受害者」**。
    if code.state and request.state and code.state != request.state:
        raise CrossSiteError(
            "state_mismatch",
            "state 不匹配",
            400,
        )

    #  ** 把「用户是谁」一起给站 **——
    #   ** 站要显示昵称、头像 **，
    #   ** 而且**有些站要按角色决定页面 **。
    display_name = ""
    email = ""
    record = await users.get(UUID(code.user_id))
    if record is not None:
        display_name = record.display_name or ""
        email = record.email.value if record.email else ""

    return SessionGrant(
        user_id=code.user_id,
        display_name=display_name,
        email=email,
        expires_in=600,
    )


async def verify_site_session(
    context: CrossSiteContext,
    request: VerifyRequest,
) -> SessionGrant:
    """站校验自己的本地会话（** 备用路径 **）。

    ** ⚠️ 这个端点**很少用 **——
    ** ** 正常情况下站自己查本地会话表就够了 **。
    ** ** 只有「站不想存会话」时才走这里 **。

    Args:
        context: 跨站上下文
        request: 校验请求

    Returns:
        授权结果

    Raises:
        CrossSiteError: client 没注册 / secret 不对
    """
    client = await context.clients.get(request.client_id)
    if client is None:
        raise CrossSiteError(
            "unknown_client",
            f"未注册的 client：{request.client_id}",
            400,
        )

    #  ** ⚠️ 常数时间比较 **。
    if not hmac.compare_digest(
        client.client_secret.encode("utf-8"),
        request.client_secret.encode("utf-8"),
    ):
        raise CrossSiteError(
            "invalid_client_secret",
            "client secret 不对",
            401,
        )

    return SessionGrant(user_id=request.user_id)
