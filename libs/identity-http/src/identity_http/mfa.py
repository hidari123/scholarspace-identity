"""MFA 用例 —— ** 注册通行密钥 / 绑定 TOTP / 验证 **。

=====================================================================
⚠️ 为什么 MFA 是「登录流程里的一段」
=====================================================================

** authentik 的 **staged user** 模型 **：
> 「Enrollment flow = Email stage + User Write stage.
> ** MFA stage 在中间 **——** 没通过就**不写用户**。」

** ⇒ 我们也一样 **——
** ** ** 密码对了但 MFA 没过 **⇒ ** ** 不给会话 **。

=====================================================================
⚠️ ⚠️ 为什么要「先验证再启用」
=====================================================================

** 通配符绑定 **：
- ** ** 用户扫了二维码 **；
- ** ** 但用户**没确认**那个码能用 **。

** ⇒ 绑定流程 **：
1. ** ** 服务端生成密钥 **，** 把 URI 给前端 **；
2. ** ** 前端显示二维码 **；
3. ** ** 用户用 App 扫 **；
4. ** ** 用户把 App 上的 6 位码填回来 **；
5. ** ** 服务端**校验那个码** ——** 对了才启用 **。

** ⇒ ** 校验通过之前 **，** 那个密钥 **不算数 **。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from identity_core.mfa import TotpSecret, WebAuthnCredential
from identity_providers import (
    TotpService,
    WebAuthnError,
    WebAuthnService,
    b64url_encode,
)
from identity_providers.webauthn import AssertionInput, b64url_decode

from identity_http.mfa_ports import MfaRepository, WebAuthnChallengeRepository

__all__ = [
    "MfaChallenge",
    "MfaContext",
    "MfaError",
    "authenticate_with_totp",
    "authenticate_with_webauthn",
    "begin_totp_enrollment",
    "begin_webauthn_enrollment",
    "complete_totp_enrollment",
    "complete_webauthn_enrollment",
    "list_mfa_methods",
]


class MfaError(Exception):
    """MFA 出错。

    ⚠️ ** 带一个错误码 **——
    ** ** 前端要靠它显示不同的提示 **。
    """

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        """初始化。

        Args:
            code: 错误码
            message: 错误说明
            status_code: HTTP 状态码
        """
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class MfaContext:
    """MFA 需要的依赖（** 打包 **）。

    ⚠️ ** 为什么要打包 **——
       ** ** 参数超过 5 个 ruff 会报 `PLR0913` **，
       ** ** 而且「一堆散参数」根本记不住谁是谁 **。
    """

    #: MFA 配置仓储。
    repository: MfaRepository

    #: challenge 仓储。
    challenges: WebAuthnChallengeRepository

    #: WebAuthn 服务。
    webauthn: WebAuthnService

    #: TOTP 服务。
    totp: TotpService


@dataclass(frozen=True, slots=True)
class MfaChallenge:
    """一次 MFA 挑战的中间态。

    ⚠️ ** challenge 存外部 **——
    ** ** ** 仓库里存着，** 验证时取出来 **。
    """

    #: challenge（** base64url **）。
    challenge: str

    #: 用途。
    purpose: str

    #: 额外的数据（** 比如 TOTP 的密钥 **）。
    payload: dict[str, Any]


# ══════════════════════════════════════════════════════════
# 通行密钥
# ══════════════════════════════════════════════════════════


async def begin_webauthn_enrollment(
    context: MfaContext,
    *,
    user_id: str,
    username: str,
    display_name: str = "",
) -> dict[str, Any]:
    """开始注册通行密钥。

    ⚠️ ** 第一步 **——** 发 challenge **，
    ** ** ** 前端拿 challenge 去问认证器 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        username: 用户名（** 显示给用户看 **）
        display_name: 昵称

    Returns:
        `PublicKeyCredentialCreationOptions`（** 再带上 `challenge` **）
    """
    challenge = context.webauthn.generate_challenge()
    await context.challenges.put(challenge, user_id, purpose="register")

    options = context.webauthn.registration_options(
        challenge=challenge,
        user_id=user_id,
        username=username,
        display_name=display_name,
    )
    #  ** ⚠️ 前端要拿 challenge **——
    #   ** ** 所以这里**再带一份**（** base64url 的 **）。
    options["challenge"] = challenge
    return options


async def complete_webauthn_enrollment(
    context: MfaContext,
    *,
    user_id: str,
    response: dict[str, Any],
    name: str = "",
) -> WebAuthnCredential:
    """完成注册通行密钥。

    ⚠️ ** 第二步 **——** 验证 attestation **，
    ** ** ** 存下公钥 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        response: 前端传来的 `PublicKeyCredential`
        name: 设备名

    Returns:
        存好的通行密钥

    Raises:
        MfaError: 验证失败
    """
    challenge = _extract_challenge(response)
    taken = await context.challenges.take(challenge)
    if taken is None:
        raise MfaError("mfa_challenge_expired", "challenge 不存在或已用过", 400)
    challenge_user_id, purpose = taken
    if purpose != "register" or challenge_user_id != user_id:
        raise MfaError("mfa_challenge_invalid", "challenge 对不上", 400)

    try:
        credential_id, public_key, transports = context.webauthn.verify_registration(
            response=response,
            expected_challenge=challenge,
        )
    except WebAuthnError as exc:
        raise MfaError("mfa_registration_failed", str(exc), 400) from exc

    credential = WebAuthnCredential(
        credential_id=credential_id,
        user_id=user_id,
        public_key=public_key,
        transports=transports,
        name=name,
    )
    await context.repository.add_webauthn_credential(user_id, credential)
    return credential


async def authenticate_with_webauthn(
    context: MfaContext,
    *,
    user_id: str,
    response: dict[str, Any],
) -> None:
    """用通行密钥验证。

    ⚠️ ** 验证失败就抛 `MfaError` **——
    ** ** ** 不给会话 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        response: 前端传来的 `PublicKeyCredential`

    Raises:
        MfaError: 验证失败
    """
    challenge = _extract_challenge(response)
    taken = await context.challenges.take(challenge)
    if taken is None:
        raise MfaError("mfa_challenge_expired", "challenge 不存在或已用过", 400)

    secret = await context.repository.get(user_id)
    if secret is None or not secret.webauthn_credentials:
        raise MfaError("mfa_not_enrolled", "还没注册通行密钥", 400)

    credential_id = _extract_credential_id(response)
    credential = secret.credential_by_id(credential_id)
    if credential is None:
        raise MfaError("mfa_unknown_credential", "这个通行密钥不认识", 400)

    try:
        new_count = context.webauthn.verify_assertion(
            AssertionInput(
                response=response,
                expected_challenge=challenge,
                public_key_cose=credential.public_key,
                credential_id=credential.credential_id,
                sign_count=credential.sign_count,
            ),
        )
    except WebAuthnError as exc:
        raise MfaError("mfa_verification_failed", str(exc), 401) from exc

    await context.repository.update_sign_count(user_id, credential.credential_id, new_count)


# ══════════════════════════════════════════════════════════
# TOTP
# ══════════════════════════════════════════════════════════


async def begin_totp_enrollment(
    context: MfaContext,
    *,
    user_id: str,
    issuer: str = "ScholarSpace",
    account: str = "",
) -> dict[str, Any]:
    """开始绑定 TOTP。

    ⚠️ ** 生成密钥 **——** ** 但**先不启用 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        issuer: 发行者
        account: 账户名

    Returns:
        (密钥, URI)
    """
    secret = TotpSecret.generate(issuer=issuer, account=account)
    #  ** ⚠️ 先存着，但**不启用** **——
    #   ** ** 等用户用 App 验证通过才启用 **。
    await context.repository.set_totp(user_id, secret)
    return {
        "secret": secret.secret,
        "uri": secret.provisioning_uri(),
    }


async def complete_totp_enrollment(
    context: MfaContext,
    *,
    user_id: str,
    code: str,
) -> None:
    """完成绑定 TOTP。

    ⚠️ ** 校验那个 6 位码 **——
    ** ** ** 对了才启用 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        code: 用户填的码

    Raises:
        MfaError: 校验失败
    """
    secret = await context.repository.get(user_id)
    if secret is None or secret.totp is None:
        raise MfaError("mfa_not_enrolled", "还没开始绑定 TOTP", 400)

    if not context.totp.verify(secret.totp.secret, code):
        raise MfaError("mfa_invalid_code", "验证码不对", 400)

    await context.repository.set_totp(user_id, secret.totp)


async def authenticate_with_totp(
    context: MfaContext,
    *,
    user_id: str,
    code: str,
) -> None:
    """用 TOTP 验证。

    Args:
        context: MFA 上下文
        user_id: 用户 ID
        code: 用户填的码

    Raises:
        MfaError: 验证失败
    """
    secret = await context.repository.get(user_id)
    if secret is None or secret.totp is None:
        raise MfaError("mfa_not_enrolled", "还没绑定 TOTP", 400)

    if not context.totp.verify(secret.totp.secret, code):
        raise MfaError("mfa_invalid_code", "验证码不对", 401)


# ══════════════════════════════════════════════════════════
# 查询
# ══════════════════════════════════════════════════════════


async def list_mfa_methods(context: MfaContext, user_id: str) -> list[str]:
    """列用户已启用的二次验证方式。

    ⚠️ ** 按优先级排 **——
    ** ** ** WebAuthn 在前 **。

    Args:
        context: MFA 上下文
        user_id: 用户 ID

    Returns:
        方式列表
    """
    secret = await context.repository.get(user_id)
    if secret is None:
        return []
    return [str(method) for method in secret.methods()]


# ══════════════════════════════════════════════════════════
# 内部
# ══════════════════════════════════════════════════════════


def _extract_challenge(response: dict[str, Any]) -> str:
    """从响应里取 challenge（** 内部 **）。

    ⚠️ ** challenge 在 `clientDataJSON` 里 **——
    ** ** 得先解开 **。

    Args:
        response: 前端响应

    Returns:
        challenge

    Raises:
        MfaError: 取不到
    """
    raw = response.get("response") or {}
    client_data = raw.get("clientDataJSON")
    if not client_data:
        raise MfaError("mfa_invalid_response", "响应里没有 clientDataJSON", 400)

    try:
        parsed = json.loads(b64url_decode(str(client_data)))
    except (ValueError, TypeError) as exc:
        raise MfaError("mfa_invalid_response", "clientDataJSON 解不开", 400) from exc

    challenge = parsed.get("challenge") if isinstance(parsed, dict) else None
    if not challenge:
        raise MfaError("mfa_invalid_response", "响应里没有 challenge", 400)
    return str(challenge)


def _extract_credential_id(response: dict[str, Any]) -> str:
    """从响应里取凭据 ID（** 内部 **）。

    Args:
        response: 前端响应

    Returns:
        凭据 ID

    Raises:
        MfaError: 取不到
    """
    raw = response.get("response") or {}
    credential_id = raw.get("id") or response.get("id")
    if not credential_id:
        raise MfaError("mfa_invalid_response", "响应里没有凭据 ID", 400)
    return b64url_encode(str(credential_id).encode())
