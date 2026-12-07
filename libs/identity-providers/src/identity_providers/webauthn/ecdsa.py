"""ECDSA 验签 —— ** 纯标准库实现 **。

=====================================================================
为什么自己实现
=====================================================================

** Python 标准库没有椭圆曲线 API **——
** ** `cryptography` 是外部依赖 **，
** ** 而 `identity-providers` 的设计是「零依赖也能跑」**。

** ⇒ 纯大整数运算 **。

=====================================================================
⚠️ 算的是什么
=====================================================================

** ECDSA 验签 **：
```
给定：
  - 消息哈希 e
  - 公钥点 Q = (x, y)
  - 签名 (r, s)

验证：
  1. w = s⁻¹ mod n
  2. u1 = e · w mod n
     u2 = r · w mod n
  3. R = u1·G + u2·Q
  4. R.x mod n == r  ？  有效
```

** ⇒ 只需要「点加」「点乘」**——
** ** ** 标量乘用「倍增法」**（** O(log n) **）。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "CURVES",
    "Curve",
    "InvalidSignatureError",
    "verify_ecdsa",
]


class InvalidSignatureError(ValueError):
    """签名无效。"""


#: 未压缩点的首字节 —— ** `04` **。
UNCOMPRESSED_POINT_PREFIX = 0x04

#: DER —— ** SEQUENCE 的标记 **。
DER_SEQUENCE_TAG = 0x30
#: DER —— ** INTEGER 的标记 **。
DER_INTEGER_TAG = 0x02
#: DER —— ** 长格式的标记 **（** `>= 0x80` 就是长格式 **）。
DER_LONG_FORM = 0x80
#: DER —— ** 长格式长度字节的掩码 **（** 低 7 位 **）。
DER_SHORT_FORM_MAX = 0x7F
#: DER —— ** 签名最短长度 **（** SEQUENCE + 两个 INTEGER **）。
DER_MIN_SIGNATURE_LENGTH = 8
#: DER —— ** 头部最少两个字节 **（** 标记 + 长度 **）。
DER_MIN_HEADER_LENGTH = 2
#: DER —— ** 长格式长度字节的个数上限 **。
DER_MAX_LENGTH_BYTES = 4


@dataclass(frozen=True, slots=True)
class Curve:
    """一条椭圆曲线。

    ⚠️ ** 参数来自 NIST FIPS 186-4 **——
    ** ** `p` 是素数域 **，** `a` / `b` 是曲线方程 **，
    ** ** `n` 是阶 **，** `G` 是基点 **。
    """

    name: str
    p: int
    a: int
    b: int
    n: int
    gx: int
    gy: int
    size: int

    def contains(self, point: tuple[int, int]) -> bool:
        """点在曲线上吗。

        Args:
            point: (x, y)

        Returns:
            在返回 `True`
        """
        x, y = point
        if not (0 <= x < self.p and 0 <= y < self.p):
            return False
        left = (y * y) % self.p
        right = (x * x * x + self.a * x + self.b) % self.p
        return left == right


#: P-256（** NIST P-256 **，** WebAuthn 的主力 **）。
P256 = Curve(
    name="P-256",
    p=0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF,
    a=0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFC,
    b=0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B,
    n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551,
    gx=0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
    gy=0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5,
    size=32,
)

#: P-384（** NIST P-384 **）。
P384 = Curve(
    name="P-384",
    p=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFFFF0000000000000000FFFFFFFF,
    a=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFFFF0000000000000000FFFFFFFC,
    b=0xB3312FA7E23EE7E4988E056BE3F82D19181D9C6EFE8141120314088F5013875AC656398D8A2ED19D2A85C8EDD3EC2AEF,
    n=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFC7634D81F4372DDF581A0DB248B0A77AECEC196ACCC52973,
    gx=0xAA87CA22BE8B05378EB1C71EF320AD746E1D3B628BA79B9859F741E082542A385502F25DBF55296C3A545E3872760AB7,
    gy=0x3617DE4A96262C6F5D9E98BF9292DC29F8F41DBD289A147CE9DA3113B5F0B8C00A60B1CE1D7E819D7A431D7C90EA0E5F,
    size=48,
)

#: P-521（** NIST P-521 **）。
P521 = Curve(
    name="P-521",
    p=int(
        "01FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF"
        "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF"
        "FFFF",
        16,
    ),
    a=int(
        "01FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF"
        "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF"
        "FFFC",
        16,
    ),
    b=int(
        "0051953EB9618E1C9A1F929A21A0B68540EEA2DA725B99B315F3B8B489918EF1"
        "09E156193951EC7E937B1652C0BD3BB1BF073573DF883D2C34F1EF451FD46B50"
        "3F00",
        16,
    ),
    n=int(
        "01FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF"
        "FFFA51868783BF2F966B7FCC0148F709A5D03BB5C9B8899C47AEBB6FB71E91386"
        "409",
        16,
    ),
    gx=int(
        "00C6858E06B70404E9CD9E3ECB662395B4429C648139053FB521F828AF606B4D"
        "3DBAA14B5E77EFE75928FE1DC127A2FFA8DE3348B3C1856A429BF97E7E31C2E5"
        "BD66",
        16,
    ),
    gy=int(
        "011839296A789A3BC0045C8A5FB42C7D1BD998F54449579B446817AFBD17273E"
        "662C97EE72995EF42640C550B9013FAD0761353C7086A272C24088BE94769FD1"
        "6650",
        16,
    ),
    size=66,
)

#: 曲线表 —— ** 按 COSE `crv` 索引 **。
CURVES: dict[int, Curve] = {1: P256, 2: P384, 3: P521}


def verify_ecdsa(
    *,
    curve: Curve,
    public_key: bytes,
    message_hash: bytes,
    signature: bytes,
) -> bool:
    """验 ECDSA 签名。

    ⚠️ ** 签名格式 **——
    ** ** WebAuthn 用的是 **DER 编码** 的 `(r, s)` **，
    ** ** 不是 IEEE-P1363 的固定长度拼接 **。
    ** ⇒ 这里先解 DER **。

    Args:
        curve: 曲线
        public_key: 未压缩公钥点（** `04 || x || y` **）
        message_hash: 消息哈希
        signature: DER 编码的签名

    Returns:
        有效返回 `True`

    Raises:
        InvalidSignatureError: 签名格式不对
    """
    r, s = _decode_der_signature(signature)
    point = _decode_public_key(curve, public_key)
    return _verify_raw(curve=curve, point=point, message_hash=message_hash, r=r, s=s)


def _verify_raw(
    *,
    curve: Curve,
    point: tuple[int, int],
    message_hash: bytes,
    r: int,
    s: int,
) -> bool:
    """验签的核心（** 内部 **）。

    Args:
        curve: 曲线
        point: 公钥点
        message_hash: 消息哈希
        r: 签名的 r
        s: 签名的 s

    Returns:
        有效返回 `True`
    """
    n = curve.n
    if not (1 <= r < n and 1 <= s < n):
        return False

    e = int.from_bytes(message_hash, "big")

    try:
        w = pow(s, -1, n)
    except ValueError:
        return False

    u1 = (e * w) % n
    u2 = (r * w) % n

    point1 = _scalar_mult(curve, u1, (curve.gx, curve.gy))
    point2 = _scalar_mult(curve, u2, point)
    combined = _point_add(curve, point1, point2)

    if combined is None:
        return False

    x, _ = combined
    return (x % n) == r


def _scalar_mult(
    curve: Curve,
    scalar: int,
    point: tuple[int, int],
) -> tuple[int, int] | None:
    """标量乘（** 内部 **）。

    ⚠️ ** 倍增法 **——** O(log n) **。

    Args:
        curve: 曲线
        scalar: 标量
        point: 基点

    Returns:
        结果点；无穷远返回 `None`
    """
    if scalar % curve.n == 0:
        return None

    result: tuple[int, int] | None = None
    addend: tuple[int, int] | None = point
    k = scalar % curve.n

    while k:
        if k & 1:
            result = _point_add(curve, result, addend)
        doubled = _point_add(curve, addend, addend)
        if doubled is None:
            break
        addend = doubled
        k >>= 1

    return result


def _point_add(
    curve: Curve,
    p1: tuple[int, int] | None,
    p2: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """点加（** 内部 **）。

    Args:
        curve: 曲线
        p1: 点 1
        p2: 点 2

    Returns:
        和；无穷远返回 `None`
    """
    if p1 is None:
        return p2
    if p2 is None:
        return p1

    x1, y1 = p1
    x2, y2 = p2
    p = curve.p

    if x1 == x2:
        if (y1 + y2) % p == 0:
            return None
        #  ** 倍点 **——** 斜率公式退化 **。
        lam = (3 * x1 * x1 + curve.a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p

    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def _decode_public_key(curve: Curve, public_key: bytes) -> tuple[int, int]:
    """解未压缩公钥（** 内部 **）。

    Args:
        curve: 曲线
        public_key: `04 || x || y`

    Returns:
        (x, y)

    Raises:
        InvalidSignatureError: 格式不对
    """
    size = curve.size
    if len(public_key) != 1 + size * 2 or public_key[0] != UNCOMPRESSED_POINT_PREFIX:
        raise InvalidSignatureError("公钥格式不对")

    x = int.from_bytes(public_key[1 : 1 + size], "big")
    y = int.from_bytes(public_key[1 + size :], "big")
    return (x, y)


def _decode_der_signature(signature: bytes) -> tuple[int, int]:
    """解 DER 编码的签名（** 内部 **）。

    ⚠️ ** DER 结构 **——
    ```
    SEQUENCE {
      INTEGER r
      INTEGER s
    }
    ```

    Args:
        signature: DER 字节

    Returns:
        (r, s)

    Raises:
        InvalidSignatureError: 格式不对
    """
    if len(signature) < DER_MIN_SIGNATURE_LENGTH or signature[0] != DER_SEQUENCE_TAG:
        raise InvalidSignatureError("签名不是 DER SEQUENCE")

    offset = _der_content_offset(signature)

    def read_int(at: int) -> tuple[int, int]:
        """读一个 DER INTEGER（** 内部 **）。"""
        if at >= len(signature) or signature[at] != DER_INTEGER_TAG:
            raise InvalidSignatureError("DER INTEGER 标记不对")
        length = signature[at + 1]
        raw = signature[at + 2 : at + 2 + length]
        if len(raw) != length:
            raise InvalidSignatureError("DER INTEGER 长度不对")
        return int.from_bytes(raw, "big"), at + 2 + length

    r, offset = read_int(offset)
    s, offset = read_int(offset)
    return r, s


def _der_content_offset(data: bytes) -> int:
    """算 DER 内容的起始位置（** 内部 **）。

    ⚠️ ** ⚠️ 长格式长度是「陷阱」**——
    ** ** `0x86` **不是**「长度是 6」**，
    ** ** ** 是「后面 6 个字节才是长度」**。

    ** ⇒ 短格式（** `< 0x80` **）：** 内容紧跟在长度字节后面 **。
    ** ⇒ 长格式（** `>= 0x80` **）：
    ** ** 内容在「长度字节 + 长度字节的个数」后面 **。

    Args:
        data: DER 数据

    Returns:
        内容的起始位置

    Raises:
        InvalidSignatureError: 格式不对
    """
    if len(data) < DER_MIN_HEADER_LENGTH:
        raise InvalidSignatureError("DER 数据太短")

    first = data[1]
    if first < DER_LONG_FORM:
        #  ** 短格式 **——** 长度就在这一个字节里 **。
        return DER_MIN_HEADER_LENGTH

    #  ** 长格式 **——
    #   ** ** 低 7 位是「长度占几个字节」**。
    length_bytes = first & DER_SHORT_FORM_MAX
    if length_bytes == 0 or length_bytes > DER_MAX_LENGTH_BYTES:
        raise InvalidSignatureError("DER 长度字段不合法")
    if len(data) < DER_MIN_HEADER_LENGTH + length_bytes:
        raise InvalidSignatureError("DER 数据太短")

    return DER_MIN_HEADER_LENGTH + length_bytes
