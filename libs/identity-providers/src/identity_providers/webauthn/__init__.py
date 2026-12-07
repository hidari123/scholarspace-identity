"""WebAuthn / TOTP —— ** 二次验证 **。

=====================================================================
⚠️ 零依赖
=====================================================================

** CBOR / COSE / ECDSA 全部自己实现 **——
** ** 因为 `identity-providers` 的设计是「零依赖也能跑」**
**（** `BcryptHasher` / `Argon2Hasher` 都是可选的 **）。
"""

from identity_providers.webauthn.cbor import CborError, CborMap, decode, decode_map
from identity_providers.webauthn.cose import (
    COSE_ALG_ES256,
    COSE_ALG_ES384,
    COSE_ALG_ES512,
    COSE_ALG_RS256,
    CoseKey,
    UnsupportedAlgorithmError,
    parse_cose_key,
)
from identity_providers.webauthn.ecdsa import (
    CURVES,
    Curve,
    InvalidSignatureError,
    verify_ecdsa,
)
from identity_providers.webauthn.service import (
    AssertionInput,
    WebAuthnError,
    WebAuthnService,
    b64url_decode,
    b64url_encode,
)
from identity_providers.webauthn.totp import TotpError, TotpService

__all__ = [
    "COSE_ALG_ES256",
    "COSE_ALG_ES384",
    "COSE_ALG_ES512",
    "COSE_ALG_RS256",
    "CURVES",
    "AssertionInput",
    "CborError",
    "CborMap",
    "CoseKey",
    "Curve",
    "InvalidSignatureError",
    "TotpError",
    "TotpService",
    "UnsupportedAlgorithmError",
    "WebAuthnError",
    "WebAuthnService",
    "b64url_decode",
    "b64url_encode",
    "decode",
    "decode_map",
    "parse_cose_key",
    "verify_ecdsa",
]
