"""极简 CBOR 解码器 —— ** 只做 WebAuthn 需要的那部分 **。

=====================================================================
为什么自己写
=====================================================================

** `pycbor` / `cbor2` 都是外部依赖 **——
** ** `identity-providers` 的设计是「零依赖也能跑」**
**（** `BcryptHasher` / `Argon2Hasher` 都是可选的 **）。

** ⇒ 自己写一个 **。

=====================================================================
⚠️ 只支持 WebAuthn 用得到的东西
=====================================================================

| CBOR 类型 | WebAuthn 用在哪 |
|---|---|
| ** unsigned int ** | `alg` / `key_ops` |
| ** negative int ** | 不用 |
| ** byte string ** | ** 公钥、签名、challenge ** |
| ** text string ** | ** 凭据 ID（base64url 形态 **）** |
| ** array ** | ** `authenticatorData` 的 attestedCredentialData ** |
| ** map ** | ** COSE key、attestationObject ** |
| ** bool / null ** | ** `userVerified` / `backupEligible` ** |

** ⇒ 别的（** float、tag、indefinite **）**不支持就报错 **——
** ** ** 宁可报错也不能默默解错 **。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

__all__ = [
    "CborError",
    "CborMap",
    "CborValue",
    "decode",
    "decode_map",
]


#: CBOR 的 major type —— ** 0 = 无符号整数 **。
MAJOR_UNSIGNED = 0
#: CBOR 的 major type —— ** 1 = 负整数 **。
MAJOR_NEGATIVE = 1
#: CBOR 的 major type —— ** 2 = 字节串 **。
MAJOR_BYTES = 2
#: CBOR 的 major type —— ** 3 = 文本串 **。
MAJOR_TEXT = 3
#: CBOR 的 major type —— ** 4 = 数组 **。
MAJOR_ARRAY = 4
#: CBOR 的 major type —— ** 5 = map **。
MAJOR_MAP = 5
#: CBOR 的 major type —— ** 6 = tag **。
MAJOR_TAG = 6
#: CBOR 的 major type —— ** 7 = simple / float **。
MAJOR_SIMPLE = 7

#: simple value —— `false`。
SIMPLE_FALSE = 20
#: simple value —— `true`。
SIMPLE_TRUE = 21
#: simple value —— `null`。
SIMPLE_NULL = 22
#: simple value —— `undefined`。
SIMPLE_UNDEFINED = 23

#: 附加信息 —— ** 长度直接跟在后面 **。
ADDITIONAL_DIRECT = 24
#: 附加信息 —— ** 1 字节长度 **。
ADDITIONAL_1 = 25
#: 附加信息 —— ** 2 字节长度 **。
ADDITIONAL_2 = 26
#: 附加信息 —— ** 4 字节长度 **。
ADDITIONAL_4 = 27
#: 附加信息 —— ** 8 字节长度 **。
ADDITIONAL_8 = 28
#: 附加信息 —— ** 不定长 **（** WebAuthn 用不到 **）。
ADDITIONAL_INDEFINITE = 31


class CborError(ValueError):
    """CBOR 解码失败。"""


@dataclass(frozen=True, slots=True)
class CborMap:
    """一个 CBOR map。

    ⚠️ ** key 是 int 或 str **——
    ** ** WebAuthn 的 COSE key 用 int key（** COSE 标签 **）**。
    """

    entries: dict[int | str, object] = field(default_factory=dict)

    def get(self, key: int | str, default: object = None) -> object:
        """取值。

        Args:
            key: 键
            default: 默认值

        Returns:
            值
        """
        return self.entries.get(key, default)

    def require(self, key: int | str) -> object:
        """取值（** 缺了就报错 **）。

        Args:
            key: 键

        Returns:
            值

        Raises:
            CborError: 缺键
        """
        if key not in self.entries:
            raise CborError(f"CBOR map 缺键：{key}")
        return self.entries[key]

    def int_at(self, key: int | str) -> int:
        """取整数值。

        Args:
            key: 键

        Returns:
            整数

        Raises:
            CborError: 值不是整数
        """
        value = self.require(key)
        if not isinstance(value, int) or isinstance(value, bool):
            raise CborError(f"CBOR 键 {key} 不是整数")
        return value

    def bytes_at(self, key: int | str) -> bytes:
        """取字节串。

        Args:
            key: 键

        Returns:
            字节串

        Raises:
            CborError: 值不是字节串
        """
        value = self.require(key)
        if not isinstance(value, bytes):
            raise CborError(f"CBOR 键 {key} 不是字节串")
        return value


@dataclass(frozen=True, slots=True)
class CborValue:
    """解码结果的容器。

    ⚠️ ** 为什么要包一层 **——
    ** ** 因为「解码成功但不是 map」也是一种情况 **，
    ** ** ** 错误信息要说清楚 **。
    """

    value: object


def decode(data: bytes) -> object:
    """解码 CBOR。

    ⚠️ ** 只解一个顶层项 **——
    ** ** WebAuthn 的数据都是「一个 CBOR 值」**。

    Args:
        data: 字节

    Returns:
        解码结果（** `int` / `bytes` / `str` / `list` / `CborMap` / `bool` / `None` **）

    Raises:
        CborError: 解码失败
    """
    value, offset = _decode_item(data, 0)
    if offset != len(data):
        raise CborError("CBOR 数据有多余字节")
    return value


def decode_map(data: bytes) -> CborMap:
    """解码成 map。

    Args:
        data: 字节

    Returns:
        map

    Raises:
        CborError: 解码失败或不是 map
    """
    value = decode(data)
    if not isinstance(value, CborMap):
        raise CborError("CBOR 数据不是 map")
    return value


def _decode_item(data: bytes, offset: int) -> tuple[object, int]:
    """解一个 CBOR 项（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置

    Returns:
        (值, 新位置)

    Raises:
        CborError: 解码失败
    """
    if offset >= len(data):
        raise CborError("CBOR 数据意外结束")

    initial = data[offset]
    major = initial >> 5
    minor = initial & 0x1F
    offset += 1

    # ── 0: unsigned int ──────────────────────────────
    decoder = _DECODERS.get(major)
    if decoder is None:
        raise CborError(f"CBOR major type 不支持：{major}")
    return decoder(data, offset, minor)


def _read_negative(data: bytes, offset: int, minor: int) -> tuple[object, int]:
    """读负整数（** 内部 **）。

    ⚠️ ** CBOR 的负整数是「-1 - n」**。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (值, 新位置)

    Raises:
        CborError: 解码失败
    """
    value, next_offset = _read_uint(data, offset, minor)
    return -1 - value, next_offset


def _read_bytes(data: bytes, offset: int, minor: int) -> tuple[bytes, int]:
    """读字节串（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (字节串, 新位置)

    Raises:
        CborError: 解码失败
    """
    length, offset = _read_length(data, offset, minor)
    _check_bounds(data, offset, length)
    return data[offset : offset + length], offset + length


def _read_text(data: bytes, offset: int, minor: int) -> tuple[str, int]:
    """读文本串（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (文本, 新位置)

    Raises:
        CborError: 解码失败
    """
    length, offset = _read_length(data, offset, minor)
    _check_bounds(data, offset, length)
    try:
        return data[offset : offset + length].decode("utf-8"), offset + length
    except UnicodeDecodeError as exc:
        raise CborError("CBOR 文本不是合法 UTF-8") from exc


def _read_array(data: bytes, offset: int, minor: int) -> tuple[list[object], int]:
    """读数组（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (列表, 新位置)

    Raises:
        CborError: 解码失败
    """
    length, offset = _read_length(data, offset, minor)
    items: list[object] = []
    for _ in range(length):
        item, offset = _decode_item(data, offset)
        items.append(item)
    return items, offset


def _read_map(data: bytes, offset: int, minor: int) -> tuple[CborMap, int]:
    """读 map（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (map, 新位置)

    Raises:
        CborError: 解码失败
    """
    length, offset = _read_length(data, offset, minor)
    entries: dict[int | str, object] = {}
    for _ in range(length):
        key, next_offset = _decode_item(data, offset)
        if not isinstance(key, (int, str)) or isinstance(key, bool):
            raise CborError("CBOR map 的 key 必须是整数或字符串")
        map_value, offset = _decode_item(data, next_offset)
        entries[key] = map_value
    return CborMap(entries=entries), offset


def _read_tagged(data: bytes, offset: int, minor: int) -> tuple[object, int]:
    """读 tag（** 内部 **）。

    ⚠️ ** tag 的值直接忽略 **——
    ** ** WebAuthn 用不到 **。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (值, 新位置)

    Raises:
        CborError: 解码失败
    """
    _, offset = _read_uint(data, offset, minor)
    tagged, next_offset = _decode_item(data, offset)
    return tagged, next_offset


def _read_simple(offset: int, minor: int) -> tuple[object, int]:
    """读 simple value（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (值, 新位置)

    Raises:
        CborError: 不支持
    """
    if minor == SIMPLE_FALSE:
        return False, offset
    if minor == SIMPLE_TRUE:
        return True, offset
    if minor in (SIMPLE_NULL, SIMPLE_UNDEFINED):
        return None, offset
    raise CborError(f"CBOR 不支持 simple/float：{minor}")


#: major type → 解码函数（** 分派表 **）。
#:
#: ⚠️ ** 为什么要表 **——
#: ** ** if 链会「返回语句太多」**（** ruff PLR0911 **）**。
_DECODERS: dict[int, Callable[[bytes, int, int], tuple[object, int]]] = {}


def _read_uint(data: bytes, offset: int, minor: int) -> tuple[int, int]:
    """读无符号整数（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (值, 新位置)

    Raises:
        CborError: 解码失败
    """
    if minor < ADDITIONAL_DIRECT:
        return minor, offset
    if minor == ADDITIONAL_DIRECT:
        _check_bounds(data, offset, 1)
        return data[offset], offset + 1
    if minor == ADDITIONAL_1:
        _check_bounds(data, offset, 2)
        return int.from_bytes(data[offset : offset + 2], "big"), offset + 2
    if minor == ADDITIONAL_2:
        _check_bounds(data, offset, 4)
        return int.from_bytes(data[offset : offset + 4], "big"), offset + 4
    if minor == ADDITIONAL_4:
        _check_bounds(data, offset, 8)
        return int.from_bytes(data[offset : offset + 8], "big"), offset + 8
    raise CborError(f"CBOR 整数长度非法：{minor}")


def _read_length(data: bytes, offset: int, minor: int) -> tuple[int, int]:
    """读长度（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (长度, 新位置)

    Raises:
        CborError: 解码失败
    """
    if minor == ADDITIONAL_INDEFINITE:
        raise CborError("CBOR 不支持不定长")
    return _read_uint(data, offset, minor)


def _check_bounds(data: bytes, offset: int, length: int) -> None:
    """检查越界（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        length: 长度

    Raises:
        CborError: 越界
    """
    if offset + length > len(data):
        raise CborError("CBOR 数据意外结束")


#  ⚠️ ⚠️ ⚠️ 分派表在最后填 ⚠⚠️ ⚠═
#   ** ** 因为函数要**先定义**才能引用 **。
_DECODERS.update(
    {
        MAJOR_UNSIGNED: _read_uint,
        MAJOR_NEGATIVE: _read_negative,
        MAJOR_BYTES: _read_bytes,
        MAJOR_TEXT: _read_text,
        MAJOR_ARRAY: _read_array,
        MAJOR_MAP: _read_map,
        MAJOR_TAG: _read_tagged,
    },
)

#  ** simple 的签名少一个参数 **——
#   ** ** 用 lambda 包一层 **。
def _simple_decoder(data: bytes, offset: int, minor: int) -> tuple[object, int]:
    """simple 的分派包装（** 内部 **）。

    Args:
        data: 字节
        offset: 当前位置
        minor: 附加信息

    Returns:
        (值, 新位置)
    """
    del data
    return _read_simple(offset, minor)


_DECODERS[MAJOR_SIMPLE] = _simple_decoder
