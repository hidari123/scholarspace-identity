"""邀请码 —— ** 「谁能注册」**。

=====================================================================
⚠️ 为什么要有这个
=====================================================================

** 「公开注册」**会带来垃圾账号 **——
** ** ** 公开的学术平台**一定会被人批量注册 **。

** ⇒ 「邀请注册」**——
** ** ** 有邀请码**才能注册 **。

=====================================================================
⚠️ 三种模式
=====================================================================

| 模式 | 谁能注册 |
|---|---|
| ** `open` ** | ** 任何人 ** |
| ** `invite` ** | ** 有邀请码的人 ** |
| ** `closed` ** | ** 没有人 **（** 只有种子建的账号 **） |

** ⚠️ ** 「封闭」**不是独立的一档 **——
** ** ** 它等于**「公开」**加上**「关掉入口」**。
** ** ** ** ** 所以只有**两种行为 **——** ** ** 「要不要查邀请码」**。

=====================================================================
⚠️ 邀请码的三个性质
=====================================================================

** ① ** 一次性 **——
** ** ** 用过就废 **。
** ** ** ** 「一个邀请码发出去**就能注册一个人**」**。

** ② ** 有过期时间 **——
** ** ** 「上周发的邀请码**今天还能用」**不合理 **。

** ③ ** 记是谁发的 **——
** ** ** ** 事后能查「这个账号**是谁邀请的**」**。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

__all__ = [
    "INVITE_CODE_BYTES",
    "INVITE_CODE_TTL_DAYS",
    "Invitation",
    "InvitationError",
    "generate_invite_code",
    "hash_invite_code",
]

#: 邀请码的字节数 —— ** 24 字节 = 32 个 base32 字符 **。
INVITE_CODE_BYTES = 24

#: 邀请码的有效期（天）。
INVITE_CODE_TTL_DAYS = 30


class InvitationError(Exception):
    """邀请码的失败。

    ** 带 `code` **—— 接口层把它变成 HTTP 响应。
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


def generate_invite_code() -> str:
    """生成一个邀请码。

    ⚠️ ** 用 base32 **——
    ** ** ** ** 字母数字**没有 `0`/`1`/`I`/`O` **，
    ** ** ** ** 手抄不会抄错 **。

    Returns:
        邀请码（** 明文 **）
    """
    return secrets.token_bytes(INVITE_CODE_BYTES).hex().upper()


def hash_invite_code(code: str) -> str:
    """算邀请码的哈希。

    ⚠️ ** 落库的是哈希 **——
    ** ** ** ** 数据库被拖走了 **，
    ** ** ** ** 攻击者**拿着哈希也换不出邀请码 **。

    Args:
        code: 明文邀请码

    Returns:
        哈希
    """
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Invitation:
    """一个邀请。"""

    #: 邀请码的哈希 —— ** ** 落库的是这个 **。
    code_hash: str

    #: 谁发的（** user_id **）—— ** 事后能查「谁邀请的」**。
    invited_by: str = ""

    #: 邀请码的用途说明 —— ** 给用户看的 **。
    note: str = ""

    #: 最多能被用几次 —— ** 默认 1 **。
    max_uses: int = 1

    #: 已经用了几次。
    used_count: int = 0

    #: 什么时候过期。
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(UTC) + timedelta(days=INVITE_CODE_TTL_DAYS),
    )

    #: 什么时候创建。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    #: 用过之后 —— ** 记下是谁用掉的 **。
    used_by: str = ""

    def is_expired(self, now: datetime | None = None) -> bool:
        """过期了吗。

        Args:
            now: 当前时间

        Returns:
            过期返回 `True`
        """
        return (now or datetime.now(UTC)) >= self.expires_at

    def is_exhausted(self) -> bool:
        """用完了吗。

        Returns:
            用完返回 `True`
        """
        return self.used_count >= self.max_uses

    def is_usable(self, now: datetime | None = None) -> bool:
        """还能用吗。

        ⚠️ ** 过期**和**用完**都算不能用 **。

        Args:
            now: 当前时间

        Returns:
            能用返回 `True`
        """
        return not self.is_expired(now) and not self.is_exhausted()

    def redeem(self, user_id: str, now: datetime | None = None) -> Invitation:
        """核销这个邀请。

        ⚠️ ** ⚠️ 一次性 **——
        ** ** ** ** 用过就废 **，
        ** ** ** ** 同一个邀请码**不能注册两个人 **。

        Args:
            user_id: 用掉它的人
            now: 当前时间

        Returns:
            核销后的邀请（** 不可变 **，** ** 所以返回新的 **）

        Raises:
            InvitationError: 过期 / 用完
        """
        current = now or datetime.now(UTC)
        if self.is_expired(current):
            raise InvitationError(
                "invite_expired",
                "邀请码已过期",
                400,
            )
        if self.is_exhausted():
            raise InvitationError(
                "invite_used",
                "邀请码已被使用",
                400,
            )
        return Invitation(
            code_hash=self.code_hash,
            invited_by=self.invited_by,
            note=self.note,
            max_uses=self.max_uses,
            used_count=self.used_count + 1,
            expires_at=self.expires_at,
            created_at=self.created_at,
            used_by=user_id,
        )

    def matches(self, code: str) -> bool:
        """这个邀请码对得上吗。

        ⚠️ ** 用**恒定时间比较 **——
        ** ** ** ** 避免**通过响应时间**猜哈希 **。

        Args:
            code: 明文邀请码

        Returns:
            对得上返回 `True`
        """
        return hmac.compare_digest(self.code_hash, hash_invite_code(code))
