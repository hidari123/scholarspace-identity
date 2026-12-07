"""WebAuthn / TOTP 的测试 —— ** 自己实现的密码学必须自己测 **。

=====================================================================
⚠️ 为什么这些测试很重要
=====================================================================

** CBOR / COSE / ECDSA 全部是自己写的 **——
** ** 没有第三方库替我们保证正确 **。

** ⇒ 必须有**已知的测试向量**——
** ** ** 自己造一遍签名，** 再验一遍 **，
** ** ** 不验就等于没实现 **。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass

import pytest

from identity_providers.webauthn import (
    COSE_ALG_ES256,
    CURVES,
    AssertionInput,
    CborError,
    TotpService,
    WebAuthnError,
    WebAuthnService,
    b64url_encode,
    decode,
    decode_map,
    parse_cose_key,
    verify_ecdsa,
)
from identity_providers.webauthn.ecdsa import (
    InvalidSignatureError,
    _scalar_mult,
)

# ══════════════════════════════════════════════════════════
# CBOR
# ══════════════════════════════════════════════════════════


class TestCbor:
    """CBOR 解码。"""

    def test_decodes_unsigned_int(self) -> None:
        """⚠️ ** 小整数直接跟在后面 **。"""
        assert decode(b"\x17") == 23
        assert decode(b"\x18\x18") == 24
        assert decode(b"\x19\x01\x00") == 256

    def test_decodes_byte_string(self) -> None:
        """⚠️ ** 字节串 **。"""
        assert decode(b"\x44\x01\x02\x03\x04") == b"\x01\x02\x03\x04"

    def test_decodes_text_string(self) -> None:
        """⚠️ ** 文本串 **。"""
        assert decode(b"\x63abc") == "abc"

    def test_decodes_array(self) -> None:
        """⚠️ ** 数组 **。"""
        assert decode(b"\x83\x01\x02\x03") == [1, 2, 3]

    def test_decodes_map(self) -> None:
        """⚠️ ** map **。"""
        result = decode_map(b"\xa2\x01\x02\x03\x04")
        assert result.int_at(1) == 2
        assert result.int_at(3) == 4

    def test_rejects_unknown_major_type(self) -> None:
        """⚠️ ** 不支持的类型要报错 **——** 不能默默解错 **。"""
        with pytest.raises(CborError):
            decode(b"\xf9\x00\x00")

    def test_rejects_trailing_bytes(self) -> None:
        """⚠️ ** 多余的字节要报错 **。"""
        with pytest.raises(CborError):
            decode(b"\x01\x02")

    def test_rejects_truncated_data(self) -> None:
        """⚠️ ** 数据不够要报错 **。"""
        with pytest.raises(CborError):
            decode(b"\x44\x01")


# ══════════════════════════════════════════════════════════
# ECDSA
# ══════════════════════════════════════════════════════════


@dataclass(frozen=True, slots=True)
class TestKey:
    """一个测试用的密钥对。"""

    private: int
    public: tuple[int, int]


def _make_key(curve: object) -> TestKey:
    """造一个密钥对（** 内部 **）。

    ⚠️ ** 走的是和验签**同一个**点乘 **——
    ** ** 所以能互相验证 **。

    Args:
        curve: 曲线

    Returns:
        密钥对
    """
    private = secrets.randbelow(curve.n - 1) + 1
    point = _scalar_mult(curve, private, (curve.gx, curve.gy))
    return TestKey(private=private, public=point)


def _sign(curve: object, private: int, message_hash: bytes) -> bytes:
    """签一个消息（** 内部 **）。

    ⚠️ ** 用的是标准 ECDSA **，
    ** ** DER 编码 **。

    Args:
        curve: 曲线
        private: 私钥
        message_hash: 消息哈希

    Returns:
        DER 编码的签名
    """
    n = curve.n
    e = int.from_bytes(message_hash, "big")
    while True:
        k = secrets.randbelow(n - 1) + 1

        point = _scalar_mult(curve, k, (curve.gx, curve.gy))
        if point is None:
            continue
        r = point[0] % n
        if r == 0:
            continue
        s = (pow(k, -1, n) * (e + r * private)) % n
        if s == 0:
            continue
        return _der_encode(r, s)


def _der_encode(r: int, s: int) -> bytes:
    """DER 编码 `(r, s)`（** 内部 **）。

    Args:
        r: r
        s: s

    Returns:
        DER 字节
    """

    def encode_int(value: int) -> bytes:
        """编码一个 INTEGER（** 内部 **）。"""
        raw = value.to_bytes((value.bit_length() + 8) // 8, "big")
        return b"\x02" + bytes([len(raw)]) + raw

    def encode_length(length: int) -> bytes:
        """编码长度（** 内部 **）。

        ⚠️ ** 短格式 **——
        ** ** `< 0x80` 时长度直接跟在标记后面 **。
        """
        if length < 0x80:
            return bytes([length])
        raw = length.to_bytes((length.bit_length() + 7) // 8, "big")
        return bytes([0x80 | len(raw)]) + raw

    body = encode_int(r) + encode_int(s)
    return b"\x30" + encode_length(len(body)) + body


class TestEcdsa:
    """ECDSA 验签。"""

    @pytest.mark.parametrize("crv", [1, 2, 3])
    def test_sign_and_verify_round_trip(self, crv: int) -> None:
        """⚠️ ** 签了能验过 **——** 这是最基本的要求 **。"""
        curve = CURVES[crv]
        key = _make_key(curve)
        message_hash = hashlib.sha256(b"hello world").digest()

        public_key = b"\x04" + key.public[0].to_bytes(curve.size, "big") + key.public[1].to_bytes(
            curve.size,
            "big",
        )
        signature = _sign(curve, key.private, message_hash)

        assert verify_ecdsa(
            curve=curve,
            public_key=public_key,
            message_hash=message_hash,
            signature=signature,
        )

    def test_wrong_message_fails(self) -> None:
        """⚠️ ** 消息不对要验不过 **。"""
        curve = CURVES[1]
        key = _make_key(curve)
        public_key = b"\x04" + key.public[0].to_bytes(curve.size, "big") + key.public[1].to_bytes(
            curve.size,
            "big",
        )
        signature = _sign(curve, key.private, hashlib.sha256(b"a").digest())

        assert not verify_ecdsa(
            curve=curve,
            public_key=public_key,
            message_hash=hashlib.sha256(b"b").digest(),
            signature=signature,
        )

    def test_tampered_signature_fails(self) -> None:
        """⚠️ ** 签名被改过要验不过 **。"""
        curve = CURVES[1]
        key = _make_key(curve)
        public_key = b"\x04" + key.public[0].to_bytes(curve.size, "big") + key.public[1].to_bytes(
            curve.size,
            "big",
        )
        message_hash = hashlib.sha256(b"hello").digest()
        signature = bytearray(_sign(curve, key.private, message_hash))
        signature[-1] ^= 0xFF

        assert not verify_ecdsa(
            curve=curve,
            public_key=public_key,
            message_hash=message_hash,
            signature=bytes(signature),
        )

    def test_rejects_bad_public_key_format(self) -> None:
        """⚠️ ** 公钥格式不对要报错 **。"""
        with pytest.raises(InvalidSignatureError):
            verify_ecdsa(
                curve=CURVES[1],
                public_key=b"\x02short",
                message_hash=b"\x00" * 32,
                signature=b"\x30\x06\x02\x01\x01\x02\x01\x01",
            )


# ══════════════════════════════════════════════════════════
# COSE
# ══════════════════════════════════════════════════════════


def _encode_cbor_map(entries: dict[int, object]) -> bytes:
    """把一个 int-key map 编成 CBOR（** 测试辅助 **）。

    ⚠️ ** 只支持测试要用的类型 **。

    Args:
        entries: 键值对

    Returns:
        CBOR 字节
    """
    out = bytearray([0xA0 | len(entries)])
    for key, value in sorted(entries.items()):
        out.extend(_encode_cbor_int(key))
        out.extend(_encode_cbor_value(value))
    return bytes(out)


def _encode_cbor_int(value: int) -> bytes:
    """编码一个 CBOR 整数（** 测试辅助 **）。

    ⚠️ ** 负整数是「-1 - n」**——** COSE 的 `alg` 就是负的 **（** ES256 = -7 **）。

    Args:
        value: 整数

    Returns:
        CBOR 字节
    """
    if value < 0:
        n = -1 - value
        if n < 24:
            return bytes([0x20 | n])
        return bytes([0x38, n])
    if value < 24:
        return bytes([value])
    if value < 256:
        return bytes([0x18, value])
    return bytes([0x19, value >> 8, value & 0xFF])


def _encode_cbor_value(value: object) -> bytes:
    """编码一个 CBOR 值（** 测试辅助 **）。

    Args:
        value: 值

    Returns:
        CBOR 字节

    Raises:
        TypeError: 类型不支持
    """
    if isinstance(value, bool):
        raise TypeError("测试辅助不支持 bool")
    if isinstance(value, int):
        return _encode_cbor_int(value)
    if isinstance(value, bytes):
        if len(value) < 24:
            return bytes([0x40 | len(value)]) + value
        return bytes([0x58, len(value)]) + value
    raise TypeError("测试辅助只支持 int 和 bytes")


class TestCose:
    """COSE 公钥解析。"""

    def test_parses_ec2_key(self) -> None:
        """⚠️ ** EC2 的公钥要还原成未压缩点 **。"""
        x = b"\x01" * 32
        y = b"\x02" * 32
        raw = _encode_cbor_map(
            {
                1: 2,
                3: COSE_ALG_ES256,
                -1: 1,
                -2: x,
                -3: y,
            },
        )

        key = parse_cose_key(raw)

        assert key.is_ec is True
        assert key.crv == 1
        assert key.public_key == b"\x04" + x + y


# ══════════════════════════════════════════════════════════
# TOTP
# ══════════════════════════════════════════════════════════


class TestTotp:
    """TOTP（** RFC 6238 **）。"""

    def test_generates_six_digits(self) -> None:
        """⚠️ ** 口令是 6 位数字 **。"""
        service = TotpService()
        code = service.generate("JBSWY3DPEHPK3PXP")

        assert len(code) == 6
        assert code.isdigit()

    def test_verifies_correct_code(self) -> None:
        """⚠️ ** 对的能过 **。"""
        service = TotpService()
        secret = "JBSWY3DPEHPK3PXP"  # noqa: S105 -- 测试用的 base32 密钥

        assert service.verify(secret, service.generate(secret)) is True

    def test_rejects_wrong_code(self) -> None:
        """⚠️ ** 错的要不过 **。"""
        service = TotpService()
        secret = "JBSWY3DPEHPK3PXP"  # noqa: S105 -- 测试用的 base32 密钥

        assert service.verify(secret, "000000") is False

    def test_accepts_previous_window(self) -> None:
        """⚠️ ** 上一步的也要过 **——** ** 手机时间会不准 **。"""
        service = TotpService(window=1)
        secret = "JBSWY3DPEHPK3PXP"  # noqa: S105 -- 测试用的 base32 密钥
        previous = service.generate(secret, at=1_700_000_000 - 30)

        assert service.verify(secret, previous, at=1_700_000_000) is True

    def test_rejects_code_from_distant_window(self) -> None:
        """⚠️ ** 太远的要不过 **——** ** 防止重放 **。"""
        service = TotpService(window=1)
        secret = "JBSWY3DPEHPK3PXP"  # noqa: S105 -- 测试用的 base32 密钥
        old = service.generate(secret, at=1_700_000_000 - 600)

        assert service.verify(secret, old, at=1_700_000_000) is False

    def test_matches_reference_implementation(self) -> None:
        """⚠️ ** 跟 RFC 6238 的测试向量对得上 **。

        ** RFC 6238 的秘密是 ASCII `"12345678901234567890"` **——
        ** ** base32 之后是 `GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ` **。

        Args:
            无

        Returns:
            无
        """
        service = TotpService()
        secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")

        #  ** RFC 6238 的 SHA-1 测试向量 **。
        assert service.generate(secret, at=59) == "287082"

    def test_matches_hmac_reference(self) -> None:
        """⚠️ ** 跟手算的 HMAC 对得上 **。

        Args:
            无

        Returns:
            无
        """
        service = TotpService()
        secret = "JBSWY3DPEHPK3PXP"  # noqa: S105 -- 测试用的 base32 密钥
        key = base64.b32decode(secret + "=" * (-len(secret) % 8))
        counter = 1_700_000_000 // 30
        digest = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        binary = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
        expected = str(binary % 1_000_000).zfill(6)

        assert service.generate(secret, at=1_700_000_000) == expected


# ══════════════════════════════════════════════════════════
# WebAuthn 服务
# ══════════════════════════════════════════════════════════


class TestWebAuthnService:
    """WebAuthn 服务。"""

    def test_challenge_is_unique(self) -> None:
        """⚠️ ** challenge 每次都要新 **——** 复用等于没防重放 **。"""
        service = WebAuthnService(rp_id="example.com")

        assert service.generate_challenge() != service.generate_challenge()

    def test_registration_options_shape(self) -> None:
        """⚠️ ** 参数要符合 `PublicKeyCredentialCreationOptions` **。"""
        service = WebAuthnService(rp_id="example.com", rp_name="Example")

        options = service.registration_options(
            challenge="abc",
            user_id="uid",
            username="a@example.com",
        )

        assert options["rp"]["id"] == "example.com"
        assert options["user"]["id"] == "uid"
        assert options["pubKeyCredParams"][0]["type"] == "public-key"

    def test_rejects_wrong_origin(self) -> None:
        """⚠️ ** origin 不对要拒 **——** ** 这是抗钓鱼的关键 **。"""
        service = WebAuthnService(
            rp_id="example.com",
            allowed_origins=("https://example.com",),
        )
        response = {
            "response": {
                "clientDataJSON": b64url_encode(
                    json.dumps({"type": "webauthn.get", "challenge": "c", "origin": "https://evil.com"}).encode(),
                ),
            },
        }

        with pytest.raises(WebAuthnError):
            service.verify_assertion(
                _assertion_input(response, "c"),
            )

    def test_rejects_wrong_challenge(self) -> None:
        """⚠️ ** challenge 对不上要拒 **。"""
        service = WebAuthnService(rp_id="example.com", allowed_origins=("https://example.com",))
        response = {
            "response": {
                "clientDataJSON": b64url_encode(
                    json.dumps(
                        {"type": "webauthn.get", "challenge": "other", "origin": "https://example.com"},
                    ).encode(),
                ),
            },
        }

        with pytest.raises(WebAuthnError):
            service.verify_assertion(_assertion_input(response, "expected"))


def _assertion_input(response: dict, challenge: str) -> object:
    """造一个断言输入（** 测试辅助 **）。

    Args:
        response: 前端响应
        challenge: 期望的 challenge

    Returns:
        断言输入
    """
    return AssertionInput(
        response=response,
        expected_challenge=challenge,
        public_key_cose=b64url_encode(b"\x00"),
        credential_id="cred",
        sign_count=0,
    )
