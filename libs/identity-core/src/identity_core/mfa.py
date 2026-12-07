"""多因素认证（MFA）的领域模型。

=====================================================================
为什么要有这个
=====================================================================

** authentik 的说法 **：
> 「MFA is **the single most effective change** you can make to your account.」

** ⇒ 密码只是「第一道」**，
** ** 真正的防护是「第二道」**。

=====================================================================
⚠️ 为什么 WebAuthn 优先
=====================================================================

** WebAuthn Level 3 是 W3C Recommendation **（** 2026-08 **）——
** ** 而且它**抗钓鱼** **——
** ** 密码可以钓，通行密钥钓不走 **（** 它绑定了域名 **）。

** ⇒ 排序 **：
1. ** ** WebAuthn / Passkey **（** 抗钓鱼、无需输入 **）；
2. ** ** TOTP **（** 兼容性好 **）；
3. ** ** 短信验证码 **（** 最后手段 **——** SIM 可以被克隆 **）。

=====================================================================
⚠️ 领域层不碰算法
=====================================================================

** 这里只定义「是什么」**——
** ** 「怎么验证」在 `identity-providers` **。
"""

from __future__ import annotations

import base64
import enum
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

__all__ = [
    "MfaMethodType",
    "MfaSecret",
    "TotpSecret",
    "WebAuthnCredential",
    "WebAuthnRegistration",
]


class MfaMethodType(enum.StrEnum):
    """二次验证的方式。

    ⚠️ ** 排序就是优先级 **——
    ** ** WebAuthn 抗钓鱼，** 排第一 **。
    """

    WEBAUTHN = "webauthn"
    TOTP = "totp"
    SMS = "sms"


@dataclass(frozen=True, slots=True)
class WebAuthnCredential:
    """一个 WebAuthn 凭据（** 通行密钥 **）。

    ⚠️ ** 存的是「公钥 + 凭据 ID」**——
    ** ** 私钥永远在设备上 **，** 服务器拿不到 **。

    ⚠️ ** `sign_count` 是「重放检测」**——
    ** ** 每次签名计数都要加一 **，
    ** ** 计数没涨 ⇒ 可能被克隆了 **。
    """

    #: 凭据 ID（** base64url **）。
    credential_id: str

    #: 用户 ID —— ** WebAuthn 的 user handle **。
    user_id: str

    #: COSE 公钥（** base64url **）。
    public_key: str

    #: 签名计数 —— ** 重放检测用 **。
    sign_count: int = 0

    #: 通配符名（** `*.scholarspace.com` ** 这样的）。
    transports: tuple[str, ...] = ()

    #: 设备名 —— ** 「iPhone 上的 Face ID」** 这种 **。
    name: str = ""

    #: 创建时间。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    #: 最后一次使用时间。
    last_used_at: datetime | None = None

    def is_passkey(self) -> bool:
        """是不是「可携带通行密钥」**（** 同步的 **）。

        ⚠️ ** 平台认证器 + 可移动 **——
        ** ** 这才是真正的「通行密钥」**。

        Returns:
            是返回 `True`
        """
        return "hybrid" in self.transports or "internal" in self.transports


@dataclass(frozen=True, slots=True)
class WebAuthnRegistration:
    """一次「注册通行密钥」的中间态。

    ⚠️ ** 为什么要单独一个对象 **——
    ** ** 注册要分两步 **：
    1. ** ** 服务器发 challenge **；
    2. ** ** 浏览器拿 challenge 去问认证器 **；
    3. ** ** 服务器验证 attestation **。

    ** ⇒ 中间态要存下来 **（** session / redis **），
    ** ** 不然第 3 步没法验第 1 步的 challenge **。
    """

    #: challenge（** base64url **）。
    challenge: str

    #: 用户的临时 id（** WebAuthn 要求** 不含个人信息 **）。
    user_id: str

    #: 用户名 —— ** 认证器要显示给人看 **。
    username: str

    #: 昵称 —— ** 同上 **。
    display_name: str = ""

    #: 有效期 —— ** challenge 不能长期有效 **。
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(UTC) + timedelta(minutes=5),
    )

    def is_expired(self) -> bool:
        """过期了吗。

        Returns:
            过期返回 `True`
        """
        return datetime.now(UTC) >= self.expires_at


@dataclass(frozen=True, slots=True)
class TotpSecret:
    """TOTP 密钥。

    ⚠️ ** 共享密钥 **——
    ** ** 服务器和设备各存一份 **。

    ⚠️ ** ⚠️ 一定要加密存 **——
    ** ** **这是「第二道防线」的钥匙 **，
    ** ** ** 泄露了等于没开 MFA **。
    """

    #: base32 编码的密钥。
    secret: str

    #: 发行者 —— ** 验证器 App 里显示的名字 **。
    issuer: str = "ScholarSpace"

    #: 账户名 —— ** 同上 **。
    account: str = ""

    #: 有效期。
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def generate(cls, *, issuer: str = "ScholarSpace", account: str = "") -> TotpSecret:
        """生成一个新的 TOTP 密钥。

        ⚠️ ** 20 字节 **——
        ** ** RFC 4226 建议 160 位 **。

        Args:
            issuer: 发行者
            account: 账户名

        Returns:
            TOTP 密钥
        """
        raw = secrets.token_bytes(20)
        return cls(
            secret=_base32_encode(raw),
            issuer=issuer,
            account=account,
        )

    def provisioning_uri(self) -> str:
        """生成 `otpauth://` URI。

        ⚠️ ** 验证器 App 扫这个码就能绑定 **。

        Returns:
            URI
        """
        label = quote(f"{self.issuer}:{self.account}", safe="")
        return (
            f"otpauth://totp/{label}"
            f"?secret={self.secret}"
            f"&issuer={quote(self.issuer, safe='')}"
            "&algorithm=SHA1&digits=6&period=30"
        )


@dataclass(frozen=True, slots=True)
class MfaSecret:
    """用户的二次验证配置。

    ⚠️ ** 这个对象只进不出 **——
    ** ** 序列化成 JSON 就等于泄露密钥 **。
    """

    user_id: str

    #: 通行密钥。
    webauthn_credentials: tuple[WebAuthnCredential, ...] = ()

    #: TOTP。
    totp: TotpSecret | None = None

    #: 有没有任一方式已经「准备好可以用」**。
    enabled: bool = False

    def methods(self) -> tuple[MfaMethodType, ...]:
        """已启用的方式。

        Returns:
            方式列表（** 按优先级排 **）
        """
        result: list[MfaMethodType] = []
        if self.webauthn_credentials:
            result.append(MfaMethodType.WEBAUTHN)
        if self.totp is not None:
            result.append(MfaMethodType.TOTP)
        return tuple(result)

    def has_webauthn(self) -> bool:
        """有没有通行密钥。

        Returns:
            有返回 `True`
        """
        return bool(self.webauthn_credentials)

    def credential_by_id(self, credential_id: str) -> WebAuthnCredential | None:
        """按凭据 ID 找通行密钥。

        Args:
            credential_id: 凭据 ID

        Returns:
            凭据；找不到返回 `None`
        """
        for credential in self.webauthn_credentials:
            if credential.credential_id == credential_id:
                return credential
        return None


def _base32_encode(raw: bytes) -> str:
    """base32 编码（** RFC 4648 **，** 不带 padding **）。

    ⚠️ ** 为什么不用 `base64.b32encode` **——
    ** ** 它带 `=` padding **，
    ** ** ** 验证器 App 有的不认 **。

    Args:
        raw: 原始字节

    Returns:
        base32 字符串
    """
    return base64.b32encode(raw).decode("ascii").rstrip("=")
