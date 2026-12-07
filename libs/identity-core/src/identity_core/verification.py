"""邮箱验证 / 找回密码的 token —— ** 消除账号枚举 **。

⚠️ 为什么要有这一层：
   **注册时「邮箱已存在」如果返回不同的响应，**
   **等于告诉攻击者「这个邮箱注册过」** —— 他能批量探测，然后定向钓鱼。

⚠️ **改成通用错误不够**：
   · 响应时间（已注册就跳过建用户，明显更快）；
   · 有没有 `Set-Cookie`（新建的用户会拿到会话）；
   · 调 `/session/me`（有会话 200，没会话 401）。

   ⇒ 只要「注册完直接登录」，攻击者就一定能分辨。

⚠️ **正解：验证之前不给会话** ——
   「验证你的邮箱」和「你已经注册过了」两封信，
   **两条路返回一模一样的响应，不建会话、不设 cookie**。
   ⇒ 这也是 authentik 的做法（Enrollment flow = Email stage + User Write stage）。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum

__all__ = [
    "VERIFICATION_TOKEN_TTL",
    "VerificationPurpose",
    "VerificationToken",
    "build_verification_token",
    "generate_verification_token",
    "hash_verification_token",
]

#: 验证 token 的有效期（秒）—— 30 分钟。
VERIFICATION_TOKEN_TTL = 30 * 60


class VerificationPurpose(StrEnum):
    """token 的用途。

    ⚠️ ** 按用途分开 **——
    ** 邮箱验证的 token 不能拿去改密码 **。
    """

    #: 验证邮箱。
    EMAIL_VERIFY = "email_verify"
    #: 找回密码。
    #:
    #: ⚠️ ruff 会把 `PASSWORD_RESET` 当「硬编码密码」——
    #:    它是枚举值，不是密码。
    PASSWORD_RESET = "password_reset"  # noqa: S105


@dataclass(frozen=True, slots=True)
class VerificationToken:
    """一个验证 token。

    ⚠️ ** 落库的是哈希，不是明文 **——
    ** 明文只在发邮件那一刻出现 **。
    """

    #: token 哈希。
    token_hash: str
    #: 用户 id。
    user_id: str
    #: 用途。
    purpose: str
    #: 过期时间。
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC) + timedelta(seconds=VERIFICATION_TOKEN_TTL))
    #: 创建时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    #: 用掉的时间 —— ** 一次性 **。
    used_at: datetime | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        """过期了吗。

        Args:
            now: 当前时间

        Returns:
            过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at

    def is_used(self) -> bool:
        """用掉了吗。

        Returns:
            用掉返回 `True`
        """
        return self.used_at is not None


def generate_verification_token() -> str:
    """生成明文 token。

    Returns:
        URL 安全的随机串
    """
    return secrets.token_urlsafe(32)


def hash_verification_token(token: str) -> str:
    """算 token 的哈希 —— ** 落库的是哈希 **。

    Args:
        token: 明文 token

    Returns:
        哈希（** SHA-256 **）
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_verification_token(
    user_id: str,
    purpose: VerificationPurpose,
) -> tuple[VerificationToken, str]:
    """造一个 token —— ** 返回（记录, 明文）**。

    Args:
        user_id: 用户 id
        purpose: 用途

    Returns:
        (token 记录, 明文 token)
    """
    plain = generate_verification_token()
    record = VerificationToken(
        token_hash=hash_verification_token(plain),
        user_id=user_id,
        purpose=purpose.value,
    )
    return record, plain


def constant_time_equals(left: str, right: str) -> bool:
    """恒定时间比较 —— ** 防止时序攻击 **。

    ⚠️ `==` 会在第一个不同的字节就返回，
    ** 攻击者能靠响应时间逐字节猜出 token **。

    Args:
        left: 左边的值
        right: 右边的值

    Returns:
        相等返回 `True`
    """
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))
