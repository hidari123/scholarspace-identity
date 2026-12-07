"""MFA 的内存实现 —— ** 测试用 **。

=====================================================================
⚠️ ⚠️ TOTP 密钥在内存里是明文
=====================================================================

** 生产环境必须加密 **——
** ** ** 这个实现只是给测试和本地开发用的 **。

** ⇒ 但接口是一样的 **——
** ** ** 换实现不用改用例 **。
"""

from __future__ import annotations

from dataclasses import replace

from identity_core.mfa import MfaSecret, TotpSecret, WebAuthnCredential

__all__ = [
    "InMemoryMfaRepository",
    "InMemoryWebAuthnChallengeRepository",
]


class InMemoryMfaRepository:
    """MFA 配置仓储（** 内存版 **）。"""

    def __init__(self) -> None:
        """初始化。"""
        self._items: dict[str, MfaSecret] = {}

    async def get(self, user_id: str) -> MfaSecret | None:
        """取用户的 MFA 配置。

        Args:
            user_id: 用户 ID

        Returns:
            MFA 配置；没有返回 `None`
        """
        return self._items.get(user_id)

    async def save(self, secret: MfaSecret) -> None:
        """存 MFA 配置。

        Args:
            secret: MFA 配置
        """
        self._items[secret.user_id] = secret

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
        current = self._items.get(user_id) or MfaSecret(user_id=user_id)
        credentials = (*current.webauthn_credentials, credential)
        self._items[user_id] = replace(
            current,
            webauthn_credentials=credentials,
            enabled=True,
        )

    async def remove_webauthn_credential(self, user_id: str, credential_id: str) -> None:
        """删一个通行密钥。

        Args:
            user_id: 用户 ID
            credential_id: 凭据 ID
        """
        current = self._items.get(user_id)
        if current is None:
            return
        credentials = tuple(
            c for c in current.webauthn_credentials if c.credential_id != credential_id
        )
        self._items[user_id] = replace(
            current,
            webauthn_credentials=credentials,
            enabled=bool(credentials) or current.totp is not None,
        )

    async def set_totp(self, user_id: str, totp: TotpSecret | None) -> None:
        """设置（或清空）TOTP。

        Args:
            user_id: 用户 ID
            totp: TOTP 密钥；`None` 表示清空
        """
        current = self._items.get(user_id) or MfaSecret(user_id=user_id)
        self._items[user_id] = replace(
            current,
            totp=totp,
            enabled=bool(current.webauthn_credentials) or totp is not None,
        )

    async def update_sign_count(self, user_id: str, credential_id: str, sign_count: int) -> None:
        """更新签名计数。

        Args:
            user_id: 用户 ID
            credential_id: 凭据 ID
            sign_count: 新的计数
        """
        current = self._items.get(user_id)
        if current is None:
            return
        credentials = tuple(
            replace(c, sign_count=sign_count) if c.credential_id == credential_id else c
            for c in current.webauthn_credentials
        )
        self._items[user_id] = replace(current, webauthn_credentials=credentials)


class InMemoryWebAuthnChallengeRepository:
    """WebAuthn challenge 仓储（** 内存版 **）。"""

    def __init__(self) -> None:
        """初始化。"""
        self._items: dict[str, tuple[str, str]] = {}

    async def put(self, challenge: str, user_id: str, *, purpose: str = "register") -> None:
        """存一个 challenge。

        Args:
            challenge: challenge
            user_id: 用户 ID
            purpose: 用途
        """
        self._items[challenge] = (user_id, purpose)

    async def take(self, challenge: str) -> tuple[str, str] | None:
        """取并删除一个 challenge。

        Args:
            challenge: challenge

        Returns:
            (用户 ID, 用途)；不存在返回 `None`
        """
        return self._items.pop(challenge, None)
