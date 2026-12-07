"""MFA 的端口 —— ** 二次验证的存储契约 **。

=====================================================================
⚠️ 为什么要单独一个端口
=====================================================================

** MFA 的数据有两个特点 **：
1. ** ** 存的是**密钥** **（** TOTP 共享密钥、WebAuthn 公钥 **）；
2. ** ** 要按「用户 + 类型」查 **。

** ⇒ 跟「用户」「会话」的结构都不一样 **，
** ⇒ 单独一个端口 **。

=====================================================================
⚠️ ⚠️ 安全要求
=====================================================================

** TOTP 共享密钥 **绝对不能明文落库 **——
** ** **它是「第二道防线」的钥匙 **，
** ** ** 泄露了等于没开 MFA **。

** ⇒ 端口的契约里写明了 **：** 实现方必须加密存 **。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from identity_core.mfa import MfaSecret, TotpSecret, WebAuthnCredential

__all__ = [
    "MfaRepository",
    "WebAuthnChallengeRepository",
]


@runtime_checkable
class MfaRepository(Protocol):
    """MFA 配置仓储。"""

    async def get(self, user_id: str) -> MfaSecret | None:
        """取用户的 MFA 配置。

        ⚠️ ** 没配过返回 `None` **——
        ** ** 「没配」跟「配了但没启用」**是两回事 **。

        Args:
            user_id: 用户 ID

        Returns:
            MFA 配置；没有返回 `None`
        """
        ...

    async def save(self, secret: MfaSecret) -> None:
        """存 MFA 配置。

        ⚠️ ** 实现方必须加密存 TOTP 密钥 **。

        Args:
            secret: MFA 配置
        """
        ...

    async def add_webauthn_credential(
        self,
        user_id: str,
        credential: WebAuthnCredential,
    ) -> None:
        """加一个通行密钥。

        Args:
            user_id: 用户 ID
            credential: 通行密钥
        """
        ...

    async def remove_webauthn_credential(self, user_id: str, credential_id: str) -> None:
        """删一个通行密钥。

        Args:
            user_id: 用户 ID
            credential_id: 凭据 ID
        """
        ...

    async def set_totp(self, user_id: str, totp: TotpSecret | None) -> None:
        """设置（或清空）TOTP。

        Args:
            user_id: 用户 ID
            totp: TOTP 密钥；`None` 表示清空
        """
        ...

    async def update_sign_count(self, user_id: str, credential_id: str, sign_count: int) -> None:
        """更新签名计数。

        ⚠️ ** 必须更新 **——
        ** ** ** 不更新下次就没法检测克隆 **。

        Args:
            user_id: 用户 ID
            credential_id: 凭据 ID
            sign_count: 新的计数
        """
        ...


@runtime_checkable
class WebAuthnChallengeRepository(Protocol):
    """WebAuthn challenge 仓储。

    ⚠️ ** challenge 必须是一次性的 **——
    ** ** 用过就删 **，
    ** ** ** 不然同一个 challenge 能用两次 **。
    """

    async def put(self, challenge: str, user_id: str, *, purpose: str = "register") -> None:
        """存一个 challenge。

        Args:
            challenge: challenge
            user_id: 用户 ID
            purpose: 用途（** register / authenticate **）
        """
        ...

    async def take(self, challenge: str) -> tuple[str, str] | None:
        """取并删除一个 challenge。

        ⚠️ ** ** 取走就没了 **——
        ** ** ** 保证「一次性」**。

        Args:
            challenge: challenge

        Returns:
            (用户 ID, 用途)；不存在返回 `None`
        """
        ...
