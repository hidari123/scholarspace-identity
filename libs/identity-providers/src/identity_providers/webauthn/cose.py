"""COSE 密钥解析 —— ** 把 WebAuthn 的公钥变成能验签的东西 **。

=====================================================================
COSE 是什么
=====================================================================

** WebAuthn 的公钥不是 PEM **——
** ** 是 **COSE_Key** **（** CBOR 编码 **）。

** 结构 **：
```
{
  1:  2,           # kty = EC2
  3:  -7,          # alg = ES256
  -1: 1,           # crv = P-256
  -2: x 坐标 (32 字节),
  -3: y 坐标 (32 字节)
}
```

** ⇒ 我们要把它还原成 **未压缩的公钥点**（** `04 || x || y` **），
** ** 再用标准库的椭圆曲线算签名 **。

=====================================================================
⚠️ ⚠️ 为什么算法是「自己实现的」
=====================================================================

** Python 标准库**没有椭圆曲线 API **——
** ** `cryptography` 是外部依赖 **。

** ⇒ 纯整数运算实现 ECDSA 验签 **——
** ** 只做 P-256 / P-384 / P-521 **，
** ** 够 WebAuthn 用 **。
"""

from __future__ import annotations

from dataclasses import dataclass

from identity_providers.webauthn.cbor import CborMap, decode_map

__all__ = [
    "COSE_ALG_ES256",
    "COSE_ALG_ES384",
    "COSE_ALG_ES512",
    "COSE_ALG_RS256",
    "CoseKey",
    "UnsupportedAlgorithmError",
    "parse_cose_key",
]

#: COSE key type —— ** EC2（椭圆曲线 **）。
COSE_KTY_EC2 = 2
#: COSE key type —— ** RSA **。
COSE_KTY_RSA = 3

#: ES256 —— ECDSA + P-256 + SHA-256（** 最常见 **）。
COSE_ALG_ES256 = -7
#: ES384 —— ECDSA + P-384 + SHA-384。
COSE_ALG_ES384 = -35
#: ES512 —— ECDSA + P-521 + SHA-512。
COSE_ALG_ES512 = -36
#: RS256 —— RSASSA-PKCS1-v1_5 + SHA-256。
COSE_ALG_RS256 = -257


class UnsupportedAlgorithmError(ValueError):
    """不支持的算法。"""


@dataclass(frozen=True, slots=True)
class CoseKey:
    """一个 COSE 公钥。

    ⚠️ ** EC2 的公钥是「未压缩点」**——
    ** ** `04 || x || y` **，
    ** ** ** 这个形态是标准库能用的 **。
    """

    #: 算法（COSE alg）。
    alg: int

    #: 曲线（** 1 = P-256 **，** 2 = P-384 **，** 3 = P-521 **）。
    crv: int

    #: 未压缩公钥点（** EC2 **）。
    public_key: bytes

    #: RSA modulus（** RSA **）。
    modulus: bytes | None = None

    #: RSA exponent（** RSA **）。
    exponent: bytes | None = None

    @property
    def is_ec(self) -> bool:
        """是不是椭圆曲线。

        Returns:
            是返回 `True`
        """
        return self.crv in (1, 2, 3)


def parse_cose_key(data: bytes) -> CoseKey:
    """解析 COSE 公钥。

    Args:
        data: CBOR 编码的 COSE_Key

    Returns:
        COSE 公钥

    Raises:
        CborError: CBOR 解码失败
        UnsupportedAlgorithmError: 算法不支持
    """
    key = decode_map(data)
    return _from_map(key)


def _from_map(key: CborMap) -> CoseKey:
    """从 map 解析（** 内部 **）。

    Args:
        key: COSE map

    Returns:
        COSE 公钥

    Raises:
        CborError: 数据缺字段
        UnsupportedAlgorithmError: 算法不支持
    """
    kty = key.int_at(1)
    alg = key.int_at(3)

    #  ── EC2 ────────────────────────────────────────
    if kty == COSE_KTY_EC2:
        crv = key.int_at(-1)
        x = key.bytes_at(-2)
        y = key.bytes_at(-3)
        return CoseKey(
            alg=alg,
            crv=crv,
            public_key=b"\x04" + x + y,
        )

    #  ── RSA ────────────────────────────────────────
    if kty == COSE_KTY_RSA:
        return CoseKey(
            alg=alg,
            crv=0,
            public_key=b"",
            modulus=key.bytes_at(-1),
            exponent=key.bytes_at(-2),
        )

    raise UnsupportedAlgorithmError(f"不支持的 COSE key 类型：{kty}")
