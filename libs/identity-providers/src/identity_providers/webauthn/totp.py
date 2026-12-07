"""TOTP —— ** RFC 6238 **（** 基于时间的口令 **）。

=====================================================================
⚠️ 为什么 WebAuthn 优先但还要有 TOTP
=====================================================================

** WebAuthn 抗钓鱼 **——
** ** ** 但不是所有设备都支持 **。

** ⇒ TOTP 是「兼容性兜底」**——
** ** ** 手机验证器 App **、** 硬件令牌 **、** 任何能算 HMAC 的东西 **。

=====================================================================
⚠️ 算法
=====================================================================

```
T = floor((当前时间 - epoch) / 30)     # 时间步
H = HMAC-SHA1(密钥, T)                  # 8 字节
o = H[-1] & 0x0f                        # 动态截断
code = (o * 10^6 + ...) % 10^6          # 取 6 位
```

** ⇒ ** ** 依赖 **只有标准库**（** `hmac` / `hashlib` / `base64` **）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass

__all__ = [
    "TotpError",
    "TotpService",
]


class TotpError(ValueError):
    """TOTP 校验失败。"""


@dataclass(frozen=True, slots=True)
class TotpService:
    """TOTP 服务。

    ⚠️ ** `window` 是「允许前后差几步」**——
    ** ** ** 手机时间不准，** 不给容差会经常失败 **。
    """

    #: 时间步（** 秒 **）。
    period: int = 30

    #: 口令位数。
    digits: int = 6

    #: 允许的容差步数（** 前后各算 **）。
    window: int = 1

    #: 哈希算法。
    algorithm: str = "sha1"

    def generate(self, secret: str, *, at: float | None = None) -> str:
        """算当前口令。

        Args:
            secret: base32 密钥
            at: 时间戳（** 默认现在 **）

        Returns:
            口令

        Raises:
            TotpError: 密钥不合法
        """
        key = _decode_secret(secret)
        counter = self._counter(at)
        return self._hotp(key, counter)

    def verify(
        self,
        secret: str,
        code: str,
        *,
        at: float | None = None,
    ) -> bool:
        """验口令。

        ⚠️ ** ⚠️ 必须用恒定时间比较 **——
        ** ** ** 否则可以通过响应时间逐位猜出口令 **。

        Args:
            secret: base32 密钥
            code: 用户输入的口令
            at: 时间戳

        Returns:
            有效返回 `True`
        """
        key = _decode_secret(secret)
        counter = self._counter(at)
        candidate = code.strip().replace(" ", "")

        ok = False
        for offset in range(-self.window, self.window + 1):
            expected = self._hotp(key, counter + offset)
            #  ** 恒定时间比较 **——
            #   ** ** 所有步都算，** ** 不管对不对 **。
            ok |= hmac.compare_digest(expected, candidate)

        return ok

    def _counter(self, at: float | None) -> int:
        """算时间步（** 内部 **）。

        Args:
            at: 时间戳

        Returns:
            步数
        """
        timestamp = time.time() if at is None else at
        return int(timestamp // self.period)

    def _hotp(self, key: bytes, counter: int) -> str:
        """算 HOTP（** 内部 **）。

        Args:
            key: 密钥字节
            counter: 计数器

        Returns:
            口令
        """
        message = counter.to_bytes(8, "big")
        digest = hmac.new(key, message, getattr(hashlib, self.algorithm)).digest()

        offset = digest[-1] & 0x0F
        binary = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
        return str(binary % (10**self.digits)).zfill(self.digits)


def _decode_secret(secret: str) -> bytes:
    """解 base32 密钥（** 内部 **）。

    Args:
        secret: base32 字符串

    Returns:
        字节

    Raises:
        TotpError: 密钥不合法
    """
    padded = secret.strip().upper()
    padded += "=" * (-len(padded) % 8)
    try:
        return base64.b32decode(padded)
    except (ValueError, TypeError) as exc:
        raise TotpError("base32 密钥不合法") from exc
