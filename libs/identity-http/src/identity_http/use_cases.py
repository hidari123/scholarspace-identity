"""身份用例 —— **「你是谁」的业务逻辑**。

⚠️ 这一层是**从组装仓迁过来的**，但**适配到了 `identity_core` 的模型上**：
   · 用户是 `identity_core.entities.User`（** UUID + `EmailAddress` 值对象 **）；
   · 会话是 `identity_core.sessions.Session`；
   · 验证 token 是 `identity_core.verification.VerificationToken`。

⚠️ ** 不搬文件的原因 **——
   组装仓那套 `scholar_auth.domain.identity` 是**重复造轮子**，
   两边并存只会越分越乱。
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from identity_core.entities import CredentialType, User
from identity_core.security import SecurityEvent, SecurityEventType
from identity_core.sessions import SESSION_TTL_SECONDS, Session, generate_token
from identity_core.verification import (
    VerificationPurpose,
    build_verification_token,
    hash_verification_token,
)
from identity_providers import BcryptHasher

from identity_http.account_status import build_account_status_checker
from identity_http.consent import ConsentRepository
from identity_http.flows import build_credential, run_signup_flow
from identity_http.identity_ports import (
    EmailSender,
    IdentitySessionRepository,
    SecurityEventRepository,
    VerificationTokenRepository,
)
from identity_http.ports import CredentialRepository, UserRepository
from identity_http.storage.consent_memory import InMemoryConsentRepository

__all__ = [
    "AuthenticationError",
    "IdentityContext",
    "SignInRequest",
    "SignUpResult",
    "create_session",
    "hash_password",
    "hash_token",
    "request_email_verification",
    "sign_in",
    "sign_out",
    "sign_out_all",
    "sign_up",
    "verify_email",
]

logger = logging.getLogger(__name__)


class AuthenticationError(Exception):
    """认证失败。

    ⚠️ ** 带 `code` **—— 接口层把它变成 HTTP 响应。
    ⚠️ ** code 是契约 **—— 前端按 code 显示话术，** 不要改成中文 **。
    """

    def __init__(self, code: str, message: str = "", status_code: int = 400) -> None:
        """记录错误码、说明和 HTTP 状态码。

        Args:
            code: 错误码
            message: 说明
            status_code: HTTP 状态码
        """
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class SignInRequest:
    """登录请求 —— ** 把散参数打包 **。"""

    #: 邮箱。
    address: str
    #: 用户提交的原始密码。
    password: str
    #: 是否「记住我」。
    remember: bool = True
    #: 客户端 UA。
    user_agent: str = ""
    #: 客户端 IP。
    ip: str = ""


@dataclass(frozen=True, slots=True)
class IdentityContext:
    """身份用例要用的全部依赖 —— ** 打包在一起 **。

    ⚠️ ** 为什么要打包 **——
    ** ** 用例函数参数超过 5 个会触发 `PLR0913` **，
    ** ** 而且参数一多就容易传错顺序 **。

    ⚠️ ** ⚠️ 用到它的地方（** FastAPI 依赖 **）必须把类型标成 `Any` **——
    ** ** 否则 Pydantic 会去解析这个 dataclass **，
    ** ** 而字段是 `Protocol` **（** 仓储端口 **），
    ** ** Pydantic 解析不了 **（** 会变成 `Field` 对象 **）。

    ** ** 实测踩过：报 `'Field' object has no attribute 'get_by_email'` **。
    """

    #: 用户仓储。
    users: UserRepository
    #: 凭证仓储。
    credentials: CredentialRepository
    #: identity 自己的会话仓储。
    sessions: IdentitySessionRepository
    #: 验证 token 仓储。
    tokens: VerificationTokenRepository
    #: 邮件发送器。
    email: EmailSender
    #: 安全事件仓储。
    events: SecurityEventRepository
    #: 同意记录仓储 —— ** 「查同意记录」**要它 **。
    consents: ConsentRepository = field(default_factory=InMemoryConsentRepository)


@dataclass(frozen=True, slots=True)
class SignUpResult:
    """注册已提交的结果 —— ** ⚠️ 不含会话 **。

    ⚠️ ** 为什么不含 `user` / `session` / `token` **——
    ** 这是消除「账号枚举」的关键 **。

    ** ⇒ 两条路（邮箱是新的 / 已注册的）返回的是**同一个东西**：
    - ** 响应体一样 **；
    - ** 都没有 `Set-Cookie` **；
    - ** 调 `/session/me` 都是 401 **。

    ** ⇒ 攻击者什么都学不到 **。
    """

    #: 提示用户的文案（i18n key）。
    message_key: str = "identity.state.checkEmail"


def _hash_token(token: str) -> str:
    """算 token 的哈希 —— ** 落库的是哈希，不是明文 **。

    Args:
        token: 明文 token

    Returns:
        SHA-256 哈希
    """
    return hash_token(token)


def hash_password(password: str) -> str:
    """哈希密码 —— ** 明文绝不入库 **。

    ⚠️ 默认用 bcrypt **——
    ** ** 生产环境注入别的实现就行 **。

    Args:
        password: 原始密码

    Returns:
        哈希
    """
    return BcryptHasher().hash(password)


def hash_token(token: str) -> str:
    """算 token 的哈希 —— ** 落库的是哈希，不是明文 **。

    Args:
        token: 明文 token

    Returns:
        SHA-256 哈希
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _verify_origin() -> str:
    """邮件里的链接要用绝对地址。

    Returns:
        站点 origin
    """
    return os.environ.get("NEXT_PUBLIC_SITE_ORIGIN", "http://127.0.0.1:3000").rstrip("/")


async def request_email_verification(
    tokens: VerificationTokenRepository,
    email: EmailSender,
    user: User,
) -> str:
    """给用户发一封「验证邮箱」邮件。

    ⚠️ ** 会先删掉该用户旧的 token **——
    ** 否则旧链接还能用 **。

    Args:
        tokens: 验证 token 仓储
        email: 邮件发送器
        user: 用户

    Returns:
        明文 token（** 测试用；生产不该外泄 **）
    """
    await tokens.delete_all_for_user(str(user.user_id), VerificationPurpose.EMAIL_VERIFY.value)

    record, plain = build_verification_token(
        str(user.user_id),
        VerificationPurpose.EMAIL_VERIFY,
    )
    await tokens.put(record)

    address = user.email.value if user.email else ""
    await email.send(
        to=address,
        subject="验证你的邮箱",
        body=(
            f"你好 {user.display_name or address}，\n\n"
            "请点击下面的链接验证你的邮箱：\n\n"
            f"{_verify_origin()}/email-verify?token={plain}\n\n"
            "链接 30 分钟内有效，且只能使用一次。\n"
            "如果这不是你本人的操作，请忽略这封邮件。"
        ),
    )
    return plain


async def _notify_email_already_registered(
    tokens: VerificationTokenRepository,
    email: EmailSender,
    user: User,
) -> None:
    """给「邮箱已注册」的用户发一封提醒邮件。

    ⚠️ 这封信**不验证、不给会话**——
    ** 它只是告诉真人「你已经有账号了」**。

    ** ⇒ 攻击者拿不到这封信，** 什么都学不到 **。

    Args:
        tokens: 验证 token 仓储
        email: 邮件发送器
        user: 已存在的用户
    """
    await tokens.delete_all_for_user(str(user.user_id), VerificationPurpose.PASSWORD_RESET.value)

    record, plain = build_verification_token(
        str(user.user_id),
        VerificationPurpose.PASSWORD_RESET,
    )
    await tokens.put(record)

    address = user.email.value if user.email else ""
    await email.send(
        to=address,
        subject="你已经注册过了",
        body=(
            f"你好 {user.display_name or address}，\n\n"
            "有人用你的邮箱尝试注册 ScholarSpace，"
            "但这个邮箱**已经注册过了**。\n\n"
            f"如果是你本人，可以直接登录：{_verify_origin()}/login\n\n"
            "如果忘了密码，可以点下面的链接重置：\n\n"
            f"{_verify_origin()}/reset-password?token={plain}\n\n"
            "链接 30 分钟内有效，且只能使用一次。\n"
            "如果这不是你本人的操作，请忽略这封邮件 —— "
            "你的账号没有受到任何影响。"
        ),
    )


async def sign_up(
    context: IdentityContext,
    *,
    address: str,
    password: str,
    display_name: str = "",
) -> SignUpResult:
    """邮箱 + 密码注册 —— ** ⚠️ 消除账号枚举 **。

    ⚠️ ** 两条路返回一模一样的结果 **——
    ** 不建会话、不设 cookie、不报 `email_taken` **。

    Args:
        context: 身份上下文
        address: 邮箱
        password: 原始密码（** 用例内部哈希 **）
        display_name: 昵称

    Returns:
        注册结果（** 不含会话 **）

    Raises:
        AuthenticationError: 邮箱格式不对 / 邮箱已被占用
    """
    normalized = address.strip().lower()
    if not normalized or "@" not in normalized:
        raise AuthenticationError("invalid_email", "邮箱格式不对")

    existing = await context.users.get_by_email(normalized)
    if existing is not None:
        #  ⚠️ 邮箱已注册 —— ** 不报 `email_taken` **（那等于告诉攻击者「注册过」），
        #   ** 而是发一封「你已经注册过了」的邮件 **。
        await _notify_email_already_registered(context.tokens, context.email, existing)
        return SignUpResult()

    #  ⚠️ ⚠️ ⚠️ 走流程引擎 ⚠⚠️ ⚠═
    #   ** 「收集邮箱 → 收集密码 → 绑定邮箱 → **发验证信（挂起）** → 验证 → 建用户」**
    #   ** ** 这是「消除账号枚举」的机制 **——
    #   ** ** 流程没跑完 ⇒ **不给会话** **。
    outcome = await run_signup_flow(
        address=normalized,
        password=password,
        display_name=display_name,
    )

    if outcome.user is None:
        #  ** 流程没产出用户 **——** 说明卡在某一 stage **。
        raise AuthenticationError(
            outcome.error or "invalid_request",
            "注册流程未完成",
            status_code=400,
        )

    user = outcome.user
    await context.users.save(user)
    await context.credentials.save(build_credential(user, password))

    await request_email_verification(context.tokens, context.email, user)
    return SignUpResult()


async def verify_email(
    context: IdentityContext,
    token: str,
) -> User:
    """用 token 验证邮箱。

    ⚠️ ** 验证通过才建会话 **——
    ** 调用方（路由层）拿到 user 后自己建会话 **。

    Args:
        context: 身份上下文
        token: 明文 token

    Returns:
        验证通过的用户

    Raises:
        AuthenticationError: token 无效 / 过期 / 用途不对
    """
    record = await context.tokens.take(
        hash_verification_token(token),
        VerificationPurpose.EMAIL_VERIFY.value,
    )

    if record is None:
        raise AuthenticationError("invalid_verification_token", "验证链接无效或已被使用")

    if record.is_expired():
        raise AuthenticationError("verification_token_expired", "验证链接已过期，请重新发送")

    user = await context.users.get(UUID(record.user_id))
    if user is None or user.email is None:
        raise AuthenticationError("invalid_verification_token", "验证链接无效或已被使用")

    #  ** 标记已验证 **。
    verified = user.with_email(user.email.mark_verified())
    await context.users.save(verified)

    return verified


async def create_session(
    sessions: IdentitySessionRepository,
    user: User,
    *,
    remember: bool = True,
    user_agent: str = "",
    ip: str = "",
) -> tuple[Session, str]:
    """建一个会话。

    Args:
        sessions: 会话仓储
        user: 用户
        remember: 是否「记住我」
        user_agent: 客户端 UA
        ip: 客户端 IP

    Returns:
        (会话, ** 明文 token **)
    """
    plain = generate_token()
    ttl = SESSION_TTL_SECONDS if remember else 24 * 3600

    session = Session(
        session_id=uuid4().hex,
        user_id=user.user_id,
        token_hash=hash_token(plain),
        expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
        ip=ip,
        user_agent=user_agent,
    )
    await sessions.create(session)
    return session, plain


async def sign_in(
    context: IdentityContext,
    request: SignInRequest,
    verify_password: Callable[[str, str], bool],
) -> tuple[Session, str]:
    """邮箱 + 密码登录。

    ⚠️ ** 密码对了但邮箱没验证 **——
    ** 重发一封验证邮件，返回 `email_not_verified` **。

    ** ⇒ 这**不**构成枚举 —— 要走到这一步，** 攻击者得先有正确的密码 **。

    Args:
        context: 身份上下文
        request: 登录请求
        verify_password: 校验密码的函数（** 注入是为了不依赖具体算法 **）

    Returns:
        (会话, 明文 token)

    Raises:
        AuthenticationError: 登录失败
    """
    normalized = request.address.strip().lower()
    if not normalized or "@" not in normalized:
        raise AuthenticationError("invalid_credentials", "邮箱或密码不正确", 401)

    user = await context.users.get_by_email(normalized)
    if user is None:
        #  ** 账号不存在也走同一条路 **——
        #   ** 但仍然算一次哈希，** 免得「存在的账号」明显更快 **。
        verify_password(request.password, "")
        await context.events.record(
            SecurityEvent(
                event_type=SecurityEventType.LOGIN_FAILED,
                account=normalized,
                ip=request.ip,
                user_agent=request.user_agent,
                reason="invalid_credentials",
            )
        )
        raise AuthenticationError("invalid_credentials", "邮箱或密码不正确", 401)

    credential = await context.credentials.get_by_user_and_type(
        user.user_id,
        CredentialType.PASSWORD,
    )
    stored = (credential.secret_hash if credential else "") or ""

    if not verify_password(request.password, stored):
        await context.events.record(
            SecurityEvent(
                event_type=SecurityEventType.LOGIN_FAILED,
                account=normalized,
                ip=request.ip,
                user_agent=request.user_agent,
                reason="invalid_credentials",
            )
        )
        raise AuthenticationError("invalid_credentials", "邮箱或密码不正确", 401)

    #  ** ⚠️ 邮箱没验证不给登录 **——
    #   ** 否则「注册了但没验证」的用户能直接进 **。
    if not user.has_verified_email:
        await request_email_verification(context.tokens, context.email, user)
        await context.events.record(
            SecurityEvent(
                event_type=SecurityEventType.LOGIN_FAILED,
                account=normalized,
                ip=request.ip,
                user_agent=request.user_agent,
                reason="email_not_verified",
            )
        )
        raise AuthenticationError(
            "email_not_verified",
            "邮箱还没验证，我们重新发了一封验证邮件",
            403,
        )

    #  ** ⚠️ ⚠️ ⚠️ 账号被停用了吗 ⚠⚠️ ⚠═
    #   ** 「停用」**是 auth 侧的决定 **（** ADR-0017 **）**——
    #   ** ** ** ** 不问的话**「停用一个用户」是假的 **，
    #   ** ** ** ** ** 停了**照样能登录、能用 **。
    #
    #   ** ⇒ 问 auth **。
    account_status = await build_account_status_checker().status_of(
        str(user.user_id),
    )
    if account_status.suspended:
        await context.events.record(
            SecurityEvent(
                event_type=SecurityEventType.LOGIN_FAILED,
                account=normalized,
                ip=request.ip,
                user_agent=request.user_agent,
                reason="account_suspended",
            )
        )
        raise AuthenticationError(
            "account_suspended",
            "账号已被停用，请联系管理员",
            403,
        )

    session, plain = await create_session(
        context.sessions,
        user,
        remember=request.remember,
        user_agent=request.user_agent,
        ip=request.ip,
    )
    await context.events.record(
        SecurityEvent(
            event_type=SecurityEventType.LOGIN_SUCCEEDED,
            account=normalized,
            ip=request.ip,
            user_agent=request.user_agent,
        )
    )
    return session, plain


async def sign_out(
    sessions: IdentitySessionRepository,
    token: str,
) -> bool:
    """退出登录。

    Args:
        sessions: 会话仓储
        token: 明文 token

    Returns:
        确实删掉了返回 `True`
    """
    session = await sessions.get_by_token_hash(hash_token(token))
    if session is None:
        return False
    await sessions.delete(session.session_id)
    return True


async def sign_out_all(context: IdentityContext, user_id: str) -> int:
    """退出所有设备 —— ** 撤销这个用户的全部会话 **。

    ⚠️ ** 只退 identity 自己的 **——
    ** ** 其它站的会话靠「退出传播」通知它们撤 **。

    Args:
        context: 身份上下文
        user_id: 用户 id

    Returns:
        撤销了几个会话
    """
    return await context.sessions.delete_all_for_user(str(user_id))


def constant_time_equals(left: str, right: str) -> bool:
    """恒定时间比较。

    Args:
        left: 左边的值
        right: 右边的值

    Returns:
        相等返回 `True`
    """
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))
