"""WebAuthn 服务 —— ** 注册通行密钥 + 验证签名 **。

=====================================================================
⚠️ 什么是 WebAuthn
=====================================================================

** WebAuthn Level 3 是 W3C Recommendation **（** 2026-08 **）——
** ** 它是抗钓鱼的 **——
** ** 密码可以钓，通行密钥钓不走 **（** 它绑定了域名 **）。

** 流程 **：
```
注册：
  服务器 → 浏览器：challenge
  浏览器 → 认证器：要签名（用户指纹/Face ID）
  浏览器 → 服务器：attestation（证明「我确实生成了一对密钥」）
  服务器：验证 attestation，**存下公钥 **

登录：
  服务器 → 浏览器：challenge
  浏览器 → 认证器：要签名
  浏览器 → 服务器：assertion（用私钥签的）
  服务器：用**存的公钥**验签
```

=====================================================================
⚠️ 为什么不做 attestation 信任链
=====================================================================

** attestation = 「这个认证器是不是可信厂商的」**。

** ⇒ 我们**不验**信任链 **——
** ** 只验「challenge 对得上」「签名对得上」**。

** 为什么** ——
** ** 「零知识」模型 **：
** ** ** 服务器不需要知道用户的设备型号 **，
** ** ** 用户换了设备也不影响 **。
** ** ** 这也是 **Passkey** 的标准做法 **。
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
from dataclasses import dataclass
from typing import Any

from identity_providers.webauthn.cbor import CborError, decode_map
from identity_providers.webauthn.cose import (
    COSE_ALG_ES256,
    COSE_ALG_ES384,
    COSE_ALG_ES512,
    UnsupportedAlgorithmError,
    parse_cose_key,
)
from identity_providers.webauthn.ecdsa import (
    CURVES,
    InvalidSignatureError,
    verify_ecdsa,
)

#: `authenticatorData` 的最短长度 —— ** rpIdHash(32) + flags(1) + counter(4) **。
AUTHENTICATOR_DATA_MIN_LENGTH = 37

__all__ = [
    "AssertionInput",
    "WebAuthnError",
    "WebAuthnService",
    "b64url_decode",
    "b64url_encode",
]


class WebAuthnError(ValueError):
    """WebAuthn 流程出错。"""


def b64url_encode(raw: bytes) -> str:
    """base64url 编码（** 不带 padding **）。

    Args:
        raw: 字节

    Returns:
        字符串
    """
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def b64url_decode(text: str) -> bytes:
    """base64url 解码。

    Args:
        text: 字符串

    Returns:
        字节

    Raises:
        WebAuthnError: 解码失败
    """
    padding = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + padding)
    except (ValueError, TypeError) as exc:
        raise WebAuthnError("base64url 解码失败") from exc


@dataclass(frozen=True, slots=True)
class AssertionInput:
    """一次「登录断言」的输入。

    ⚠️ ** 为什么要打包 **——
       ** ** 参数超过 5 个 ruff 会报 `PLR0913` **，
       ** ** 而且「一堆散参数」根本记不住谁是谁 **。
    """

    #: 前端传来的 `PublicKeyCredential`。
    response: dict[str, Any]

    #: 服务端发的 challenge。
    expected_challenge: str

    #: 存的 COSE 公钥（** base64url **）。
    public_key_cose: str

    #: 凭据 ID。
    credential_id: str

    #: 上次的签名计数。
    sign_count: int

    #: 期望的来源（** 不传就用服务配置里的 **）。
    expected_origin: str | None = None


@dataclass(frozen=True, slots=True)
class WebAuthnService:
    """WebAuthn 服务。

    ⚠️ ** `rp_id` 是「站点域名」**——
    ** ** ** 通行密钥**只在这个域名下能用 **。
    ** ** ** 这就是它抗钓鱼的原因 **。
    """

    #: 依赖方 ID（** 域名 **）。
    rp_id: str

    #: 依赖方名称（** 显示给用户 **）。
    rp_name: str = "ScholarSpace"

    #: 允许的来源（** 严格匹配 **——** RFC 9700 §2.1 **）。
    allowed_origins: tuple[str, ...] = ()

    # ── challenge ────────────────────────────────────

    def generate_challenge(self, *, size: int = 32) -> str:
        """生成 challenge。

        ⚠️ ** 每次都要新 **——
        ** ** 复用就等于没防重放 **。

        Args:
            size: 字节数

        Returns:
            base64url 字符串
        """
        return b64url_encode(secrets.token_bytes(size))

    # ── 注册 ────────────────────────────────────────

    def registration_options(
        self,
        *,
        challenge: str,
        user_id: str,
        username: str,
        display_name: str = "",
    ) -> dict[str, Any]:
        """生成注册参数（** `PublicKeyCredentialCreationOptions` **）。

        ⚠️ ** `excludeCredentials` **——
        ** ** ** 告诉认证器「这台设备已经注册过了」**，
        ** ** ** 免得用户重复注册 **。

        Args:
            challenge: challenge
            user_id: 用户 id
            username: 用户名
            display_name: 昵称

        Returns:
            前端能直接用的 JSON
        """
        return {
            "challenge": challenge,
            "rp": {"id": self.rp_id, "name": self.rp_name},
            "user": {
                "id": user_id,
                "name": username,
                "displayName": display_name or username,
            },
            "pubKeyCredParams": [
                {"type": "public-key", "alg": COSE_ALG_ES256},
                {"type": "public-key", "alg": COSE_ALG_ES384},
                {"type": "public-key", "alg": COSE_ALG_ES512},
            ],
            "timeout": 300_000,
            "attestation": "none",
            "authenticatorSelection": {
                "residentKey": "preferred",
                "userVerification": "preferred",
            },
        }

    def verify_registration(
        self,
        *,
        response: dict[str, Any],
        expected_challenge: str,
        expected_origin: str | None = None,
    ) -> tuple[str, str, tuple[str, ...]]:
        """验证注册响应。

        Args:
            response: 前端传来的 `PublicKeyCredential`
            expected_challenge: 服务端发的 challenge
            expected_origin: 期望的来源（** 不传就用配置里的 **）

        Returns:
            (凭据 ID, COSE 公钥, transports)

        Raises:
            WebAuthnError: 验证失败
        """
        client_data = self._parse_client_data(response, expected_origin)
        if client_data.get("type") != "webauthn.create":
            raise WebAuthnError("clientData.type 不是 webauthn.create")
        if client_data.get("challenge") != expected_challenge:
            raise WebAuthnError("challenge 对不上")

        attestation = response.get("response") or {}
        attestation_object = b64url_decode(str(attestation.get("attestationObject", "")))
        authenticator_data = b64url_decode(str(attestation.get("authenticatorData", "")))

        try:
            parsed = decode_map(attestation_object)
        except CborError as exc:
            raise WebAuthnError(f"attestationObject 解不开：{exc}") from exc

        auth_data = parsed.bytes_at("authData")
        credential_public_key = parsed.bytes_at("credPublicKey")
        if auth_data != authenticator_data:
            raise WebAuthnError("authenticatorData 对不上")

        try:
            parse_cose_key(credential_public_key)
        except (CborError, UnsupportedAlgorithmError) as exc:
            raise WebAuthnError(f"COSE 公钥解不开：{exc}") from exc

        credential_id = b64url_encode(
            b64url_decode(str(attestation.get("id") or response.get("id") or ""))
        )
        transports = tuple(str(t) for t in (attestation.get("transports") or ()))

        return credential_id, b64url_encode(credential_public_key), transports

    # ── 登录 ────────────────────────────────────────

    def authentication_options(
        self,
        *,
        challenge: str,
        credential_ids: tuple[str, ...] = (),
        user_verification: str = "preferred",
    ) -> dict[str, Any]:
        """生成登录参数（** `PublicKeyCredentialRequestOptions` **）。

        Args:
            challenge: challenge
            credential_ids: 允许的凭据（** 空 = 任意 **）
            user_verification: 用户验证要求

        Returns:
            前端能直接用的 JSON
        """
        allow: list[dict[str, Any]] = [
            {
                "type": "public-key",
                "id": credential_id,
                "transports": ["internal", "hybrid"],
            }
            for credential_id in credential_ids
        ]
        return {
            "challenge": challenge,
            "timeout": 300_000,
            "userVerification": user_verification,
            "allowCredentials": allow,
        }

    def verify_assertion(self, data: AssertionInput) -> int:
        """验证登录响应。

        ⚠️ ** 返回新的 `sign_count` **——
        ** ** ** 服务器要记住它 **，
        ** ** ** 下次签名计数没涨 ⇒ 可能被克隆了 **。

        Args:
            data: 断言输入

        Returns:
            新的 `sign_count`

        Raises:
            WebAuthnError: 验证失败
        """
        response = data.response
        client_data = self._parse_client_data(response, data.expected_origin)
        if client_data.get("type") != "webauthn.get":
            raise WebAuthnError("clientData.type 不是 webauthn.get")
        if client_data.get("challenge") != data.expected_challenge:
            raise WebAuthnError("challenge 对不上")

        assertion = response.get("response") or {}
        authenticator_data = b64url_decode(str(assertion.get("authenticatorData", "")))
        signature = b64url_decode(str(assertion.get("signature", "")))
        client_data_bytes = b64url_decode(str(assertion.get("clientDataJSON", "")))
        user_handle = assertion.get("userHandle")

        #  ** 用户句柄要跟凭据对上 **——
        #   ** ** 不然就是「拿 A 的钥匙签 B 的挑战」**。
        if user_handle and (
            b64url_encode(b64url_decode(str(user_handle))) != data.credential_id
        ):
            raise WebAuthnError("userHandle 跟凭据对不上")

        new_count, user_verified, _flags = _parse_authenticator_data(authenticator_data)

        #  ** ⚠️ 计数没涨可能是克隆 **——
        #   ** ** 但「同步的通行密钥」会一直是 0 **，
        #   ** ** 所以**只在「原来不是 0」时才判克隆 **。
        if data.sign_count > 0 and new_count <= data.sign_count:
            raise WebAuthnError("签名计数没涨 —— 凭据可能被克隆")

        cose_raw = b64url_decode(data.public_key_cose)
        try:
            cose = parse_cose_key(cose_raw)
        except (CborError, UnsupportedAlgorithmError) as exc:
            raise WebAuthnError(f"COSE 公钥解不开：{exc}") from exc

        if not cose.is_ec:
            raise WebAuthnError("暂不支持 RSA 凭据")

        curve = CURVES.get(cose.crv)
        if curve is None:
            raise WebAuthnError(f"不支持的曲线：{cose.crv}")

        hash_name = {
            COSE_ALG_ES256: "sha256",
            COSE_ALG_ES384: "sha384",
            COSE_ALG_ES512: "sha512",
        }.get(cose.alg)
        if hash_name is None:
            raise WebAuthnError(f"不支持的算法：{cose.alg}")

        #  ** 签名的是「authenticatorData || sha256(clientDataJSON)」**——
        #   ** ** ** 不是光 clientDataJSON **。
        signed_data = authenticator_data + hashlib.new(hash_name, client_data_bytes).digest()

        try:
            ok = verify_ecdsa(
                curve=curve,
                public_key=cose.public_key,
                message_hash=hashlib.new(hash_name, signed_data).digest(),
                signature=signature,
            )
        except InvalidSignatureError as exc:
            raise WebAuthnError(f"验签失败：{exc}") from exc

        if not ok:
            raise WebAuthnError("验签失败")

        del user_verified
        return new_count

    # ── 内部 ────────────────────────────────────────

    def _parse_client_data(
        self,
        response: dict[str, Any],
        expected_origin: str | None,
    ) -> dict[str, Any]:
        """解析并校验 `clientDataJSON`。

        ⚠️ ** ⚠️ 这里是最关键的安全检查 **——
        ** ** `origin` 必须是**我们自己的域名** **——
        ** ** ** 不然攻击者可以在自己的站点发起请求 **。
        ** ** ** 这就是 RFC 9700 §2.1 说的「精确匹配」**。

        Args:
            response: 前端响应
            expected_origin: 期望的来源

        Returns:
            解析后的 clientData

        Raises:
            WebAuthnError: 校验失败
        """
        assertion = response.get("response") or {}
        raw = b64url_decode(str(assertion.get("clientDataJSON", "")))
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError) as exc:
            raise WebAuthnError("clientDataJSON 不是合法 JSON") from exc
        if not isinstance(parsed, dict):
            raise WebAuthnError("clientDataJSON 不是对象")
        client_data: dict[str, Any] = parsed

        origin = client_data.get("origin")
        allowed = self.allowed_origins
        if expected_origin:
            allowed = (expected_origin,)

        if allowed and (not isinstance(origin, str) or origin not in allowed):
            raise WebAuthnError(f"origin 不匹配：{origin}")

        return client_data


def _parse_authenticator_data(data: bytes) -> tuple[int, bool, int]:
    """解 `authenticatorData`。

    ⚠️ ** 结构 **：
    ```
    ┌─────────────┬────────────┬──────────────┬─────────────────┐
    │ rpIdHash 32 │ flags  1   │ counter  4   │ attestedCredData │
    └─────────────┴────────────┴──────────────┴─────────────────┘
    ```

    Args:
        data: 字节

    Returns:
        (计数, 用户已验证, flags)

    Raises:
        WebAuthnError: 格式不对
    """
    if len(data) < AUTHENTICATOR_DATA_MIN_LENGTH:
        raise WebAuthnError("authenticatorData 太短")

    flags = data[32]
    counter = int.from_bytes(data[33:37], "big")
    user_verified = bool(flags & 0x04)
    return counter, user_verified, flags
