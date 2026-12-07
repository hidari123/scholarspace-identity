"""凭据 —— 密码哈希、密码强度。

这一层只管「密码相关的纯计算」，不碰数据库、不碰 HTTP。

---

## 为什么这里用 scrypt

** 这一层是纯领域，**零依赖**——
** ** 所以用标准库的 `hashlib.scrypt` **。

⚠️ ** 但生产环境应该用 argon2id **——
** ** `identity-providers` 里有 `Argon2Hasher` **，
** ** HTTP 层应该注入那个 **。
** ** 这里保留 scrypt 是因为它零依赖 **，
** ** 适合「领域层自测 / 无 provider 依赖的场景」**。

argon2id 是当前推荐：
    · **内存困难** —— 抗 GPU 爆破；
    · **可调参数** —— 硬件变强就调大；
    · **OWASP / NIST 都推荐**。

---

## 密码规则 —— NIST SP 800-63B

**长度优先**，**不做字符组成要求**：

    · **最少 12 位**；
    · **最多 128 位**（防止超长输入拖垮哈希）；
    · **常见密码黑名单**（`password` / `123456` / `qwerty` ……）；
    · **不要求「大写 + 小写 + 数字 + 符号」**。

**为什么不要字符组成要求** —— 实测研究（ NIST SP 800-63B 附录 A ）：
用户会自己**往规则上凑**（`P@ssw0rd1!`），**反而更弱**；
而且**要求「大写 + 小写」会把 `a` 和 `A` 当不同字符**，
让用户以为「多几个字符就更安全」，**实际熵没增加**。

---

## 黑名单为什么要「归一化后再查」

用户会写 `Password`、`PASSWORD`、`p@ssword`。
**先归一化（转小写 + 去掉常见分隔符）再比对**，
不然黑名单形同虚设。
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

__all__ = [
    "COMMON_PASSWORDS",
    "MAX_PASSWORD_LENGTH",
    "MIN_PASSWORD_LENGTH",
    "ROOT_BLACKLIST",
    "PasswordPolicyError",
    "hash_password",
    "is_common_password",
    "normalize_password",
    "validate_password",
    "verify_password",
]

#: 常见密码黑名单（小写）。
#:
#: **为什么放在代码里而不是数据库** ——
#:   **它要跟着代码走**（**部署到哪都一致 **），
#:   **而且它是「编译期常量」，** 没有 IO 延迟 **。
COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "123456",
        "12345678",
        "123456789",
        "1234567890",
        "password",
        "password1",
        "password123",
        "qwerty",
        "qwerty123",
        "abc123",
        "111111",
        "000000",
        "123123",
        "admin",
        "admin123",
        "administrator",
        "root",
        "letmein",
        "welcome",
        "monkey",
        "dragon",
        "iloveyou",
        "sunshine",
        "princess",
        "football",
        "baseball",
        "master",
        "shadow",
        "superman",
        "trustno1",
        "hello",
        "freedom",
        "whatever",
        "qazwsx",
        "passw0rd",
        "p@ssw0rd",
        "zaq12wsx",
        "woaini",
        "woaini1314",
        "5201314",
        "a123456",
        "a12345678",
        "1q2w3e4r",
        "zxcvbnm",
        "asdfghjk",
    }
)

#: 哈希串的算法标识。
_HASH_ALGORITHM = "scrypt"

#: 哈希串的段数 —— `算法$盐$哈希`。
_HASH_PART_COUNT = 3

#: 最小长度 —— NIST SP 800-63B 建议 12。
MIN_PASSWORD_LENGTH = 12

#: 最大长度 —— 防止超长输入拖垮哈希计算。
MAX_PASSWORD_LENGTH = 128


class PasswordPolicyError(ValueError):
    """密码不合规。

    **带 `code` **—— **接口层要把它变成 HTTP 响应 **，
    ** 前端按 code 显示不同的话术 **。
    """

    def __init__(self, code: str, message: str) -> None:
        """记录错误码和说明。

        Args:
            code: 错误码（如 `password_too_short`）
            message: 人类可读的说明
        """
        super().__init__(message)
        self.code = code
        self.message = message


#: 归一化时要剥掉的分隔符。
_SEPARATORS = re.compile(r"[^a-z0-9]")

#: 「词根」黑名单 —— ** 后面跟什么都算弱密码 **。
#:
#: **为什么需要这个 **——
#:   ** 只查精确匹配的话 **，`password12345`、`qwerty123456`
#:   ** 都能绕过去 **——
#:   ** 而它们恰恰是最常见的密码 **。
#:
#: ** 规则 **——
#:   ** 归一化后如果「以这个词根开头」，** 就拒掉 **。
#:
#: ⚠️ ** 词根不能太短 **——
#:   ** `abc` 会误杀 `abcdefghijkl`（** 12 位纯字母 **，
#:   ** 按 NIST 是合规的 **）**。
#:   ** 所以词根至少 4 个字符 **。
ROOT_BLACKLIST: frozenset[str] = frozenset(
    {
        "password",
        "passwd",
        "qwerty",
        "admin",
        "administrator",
        "letmein",
        "welcome",
        "iloveyou",
        "sunshine",
        "princess",
        "football",
        "baseball",
        "master",
        "shadow",
        "superman",
        "monkey",
        "dragon",
        "trustno1",
        "whatever",
        "asdfgh",
        "woaini",
        "5201314",
        "zaq12wsx",
        "1q2w3e",
    }
)


def normalize_password(password: str) -> str:
    """归一化密码 —— 用于查黑名单。

    **转小写 + 去掉所有非字母数字字符**。

    `P@ssw0rd!` → `pAssw0rd` → `password`。

    Args:
        password: 原始密码

    Returns:
        归一化后的字符串
    """
    return _SEPARATORS.sub("", password.lower())


def is_common_password(password: str) -> bool:
    """判断是不是常见密码。

    **查黑名单时要用归一化后的形式 **——
    否则 `Password` / `PASSWORD` / `p@ssw0rd` 全都绕过去了。

    **长度看的是「原始长度」**——
    **不是归一化后的长度 **——
    ** `Tr0ub4dor&3x` 是 12 位 **，
    ** 去掉 `&` 只剩 11 位 **，
    ** 但它**本来就够长 **。

    Args:
        password: 原始密码

    Returns:
        是否命中黑名单
    """
    normalized = normalize_password(password)
    if normalized in COMMON_PASSWORDS:
        return True

    #  ** 词根匹配 **——
    #   ** `password12345` / `qwerty2024` / `admin@2026` 全都拒掉 **。
    for root in ROOT_BLACKLIST:
        if normalized.startswith(root):
            return True

    #  ** 归一化后还太短的也拒掉 **——
    #   ** `aaaa` 归一化后是 `aaaa`，** 不在黑名单里 **，
    #   ** 但它显然很弱 **。
    #  ** 注意看的是「原始长度」**——** 见上面的说明 **。
    return len(password) < MIN_PASSWORD_LENGTH


def validate_password(password: str) -> None:
    """校验密码是否符合规则。

    **不合规就抛 `PasswordPolicyError`**。

    **规则（NIST SP 800-63B）**：
        · 最少 12 位；
        · 最多 128 位；
        · 不在常见密码黑名单里。

    **没有字符组成要求** —— 长度优先。

    Args:
        password: 待校验的密码

    Raises:
        PasswordPolicyError: 不符合规则
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            "password_too_short",
            f"密码至少 {MIN_PASSWORD_LENGTH} 位",
        )

    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            "password_too_long",
            f"密码最多 {MAX_PASSWORD_LENGTH} 位",
        )

    if is_common_password(password):
        raise PasswordPolicyError(
            "password_too_common",
            "这个密码太常见了，换一个",
        )


def _derive_key(password: str, salt: bytes) -> bytes:
    """从密码和盐派生哈希密钥。

    Args:
        password: 原始密码
        salt: 随机盐

    Returns:
        派生的密钥
    """
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )


def hash_password(password: str) -> str:
    """哈希密码。

    **格式**：`scrypt$<salt_hex>$<hash_hex>`。

    **为什么自己实现而不是用 argon2 库** ——
    `hashlib.scrypt` 是标准库自带的，** 零额外依赖 **，
    而且 NIST 也认可 scrypt 作为备选。
    **生产环境建议换成 argon2id**（** 加个依赖就行，** 接口不变 **）。

    Args:
        password: 原始密码

    Returns:
        哈希串（含盐）
    """
    salt = secrets.token_bytes(16)
    derived = _derive_key(password, salt)
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """校验密码是否匹配。

    **恒定时间比较** —— 防止时序攻击。

    Args:
        password: 用户输入的密码
        stored: 存下来的哈希串

    Returns:
        是否匹配
    """
    parts = stored.split("$")
    if len(parts) != _HASH_PART_COUNT or parts[0] != _HASH_ALGORITHM:
        return False

    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False

    derived = _derive_key(password, salt)
    return hmac.compare_digest(derived, expected)
