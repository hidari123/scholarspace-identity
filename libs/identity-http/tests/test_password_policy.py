"""密码策略的测试 —— ** NIST SP 800-63B **。

⚠️ ** 这些测试锁的是「领域规则」**——
   ** 规则在 `identity_core.credentials` **，
   ** 不依赖任何 provider **。

---

## ⚠️ 为什么不要字符组成要求

** NIST SP 800-63B 附录 A 的实测研究 **：
用户会自己**往规则上凑**（`P@ssw0rd1!`），**反而更弱**；
而且**要求「大写 + 小写」会把 `a` 和 `A` 当不同字符**，
让用户以为「多几个字符就更安全」，**实际熵没增加**。

** ⇒ 长度优先，不做字符组成要求 **。
"""

from __future__ import annotations

import pytest
from identity_core.credentials import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    PasswordPolicyError,
    hash_password,
    is_common_password,
    normalize_password,
    validate_password,
    verify_password,
)


class TestPasswordPolicy:
    """密码策略。"""

    def test_minimum_length_is_twelve(self) -> None:
        """⚠️ ** 最少 12 位 **。"""
        assert MIN_PASSWORD_LENGTH == 12

        with pytest.raises(PasswordPolicyError):
            validate_password("a" * 11)

    def test_twelve_characters_pass(self) -> None:
        """⚠️ ** 12 位要过 **。"""
        validate_password("aB3" + "x" * 9)

    def test_maximum_length_is_128(self) -> None:
        """⚠️ ** 最多 128 位 **——** 防超长输入拖垮哈希 **。"""
        assert MAX_PASSWORD_LENGTH == 128

        with pytest.raises(PasswordPolicyError):
            validate_password("a" * 129)

    def test_no_character_composition_rule(self) -> None:
        """⚠️ ** 不要求字符组成 **——** 只要够长就行 **。

        ** ** NIST 的实测研究证明字符组成规则反而有害 **。
        """
        validate_password("aaaaaaaaaaaaaaaa")

    def test_common_passwords_rejected(self) -> None:
        """⚠️ ** 常见密码要拒 **。"""
        with pytest.raises(PasswordPolicyError):
            validate_password("Password123!")

    def test_common_password_with_suffix_rejected(self) -> None:
        """⚠️ ** 常见密码加后缀也要拒 **。

        ** ** 归一化之后才查黑名单 **，
        ** ** 不然 `password123` 形同虚设 **。
        """
        assert is_common_password("password123") is True
        assert is_common_password("Password123!") is True

    def test_normalization(self) -> None:
        """⚠️ ** 归一化 **——** 转小写 + 去掉分隔符 **。"""
        #  ⚠️ 归一化 = 转小写 + **去掉所有非字母数字字符** **。
        #  ** `@` 和 `!` 都被去掉，** 不是「替换成一个分隔符」**。
        assert normalize_password("P@ssw0rd!") == "pssw0rd"
        assert normalize_password("password") == "password"


class TestPasswordHashing:
    """密码哈希。"""

    def test_roundtrip(self) -> None:
        """⚠️ ** 哈希能验回来 **。"""
        hashed = hash_password("Tr0ub4dor&3-Kestrel")

        assert verify_password("Tr0ub4dor&3-Kestrel", hashed) is True
        assert verify_password("wrong-password", hashed) is False

    def test_salted(self) -> None:
        """⚠️ ** 同一个密码两次哈希不一样 **——** 说明有盐 **。"""
        first = hash_password("Tr0ub4dor&3-Kestrel")
        second = hash_password("Tr0ub4dor&3-Kestrel")

        assert first != second

    def test_malformed_hash_rejected(self) -> None:
        """⚠️ ** 哈希坏了不能崩 **——** 返回 False **。"""
        assert verify_password("Tr0ub4dor&3-Kestrel", "not-a-hash") is False
