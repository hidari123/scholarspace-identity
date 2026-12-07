"""网关签名 —— ** 跨仓调用的身份证明 **。

=====================================================================
⚠️ 为什么需要这个
=====================================================================

** 组装仓的 `auth` 服务**有网关签名机制 **：
```
X-Scholar-User-Id: <uuid>
X-Scholar-Roles: admin,editor
X-Scholar-Ts: <unix ts>
X-Scholar-Sig: <HMAC-SHA256(user_id:roles:ts, GATEWAY_SECRET)>
```

** ⇒ 下游服务验签后才认 **。

** ⚠️ ** 为什么要自己实现一遍 **——
** ** identity 仓**不能 import 组装仓的 Python 包 **（** 两个独立的仓 **）**。

** ⇒ ** 协议只有几行 **——** ** 复制一遍比加依赖更划算 **。
** ⇒ ** 两边必须用**同一个算法** **——** ** ** 下面有测试向量兜底 **。

=====================================================================
⚠️ 为什么「直接能连后端」不等于「能伪造身份」
=====================================================================

** 签名密钥**只有网关和下游服务有 **——
** ** ** 就算能直连后端 **，** 没有密钥也伪造不出签名 **。
"""

from __future__ import annotations

import hmac
import time
from dataclasses import dataclass
from hashlib import sha256

__all__ = [
    "GATEWAY_SECRET_ENV",
    "GatewayHeaders",
    "sign_gateway_headers",
    "verify_gateway_signature",
]

#: 网关密钥的环境变量名。
GATEWAY_SECRET_ENV = "SCHOLARSPAWN_GATEWAY_SECRET"  # noqa: S105 -- 这是环境变量名，不是密钥

#: 签名有效期（秒）—— ** 超时的签名一律拒绝 **。
DEFAULT_SIGNATURE_TTL = 60


@dataclass(frozen=True, slots=True)
class GatewayHeaders:
    """网关传递的身份头。"""

    #: 用户 ID。
    user_id: str

    #: 角色（** 逗号分隔 **）。
    roles: str

    #: 时间戳。
    timestamp: str

    #: 签名。
    signature: str

    def as_dict(self) -> dict[str, str]:
        """转成 HTTP header。

        Returns:
            header 字典
        """
        return {
            "X-Scholar-User-Id": self.user_id,
            "X-Scholar-Roles": self.roles,
            "X-Scholar-Ts": self.timestamp,
            "X-Scholar-Sig": self.signature,
        }


def sign_gateway_headers(
    user_id: str,
    roles: list[str] | tuple[str, ...],
    secret: str,
    timestamp: int | None = None,
) -> GatewayHeaders:
    """生成网关签名头。

    ⚠️ ** payload 的格式必须跟组装仓**一模一样 **——
    ** ** **`{user_id}:{roles}:{ts}`** **，
    ** ** ** 差一个字符就验不过 **。

    Args:
        user_id: 用户 ID
        roles: 角色列表
        secret: 网关密钥
        timestamp: Unix 时间戳（** 默认当前 **）

    Returns:
        签名头

    Raises:
        ValueError: 密钥为空
    """
    if not secret:
        raise ValueError("网关密钥不能为空")

    user_id_str = str(user_id)
    roles_str = ",".join(roles)
    ts = str(timestamp if timestamp is not None else int(time.time()))

    payload = f"{user_id_str}:{roles_str}:{ts}"
    signature = hmac.new(
        secret.encode("utf8"),
        payload.encode("utf8"),
        sha256,
    ).hexdigest()

    return GatewayHeaders(
        user_id=user_id_str,
        roles=roles_str,
        timestamp=ts,
        signature=signature,
    )


def verify_gateway_signature(
    headers: GatewayHeaders,
    secret: str,
    ttl_seconds: int = DEFAULT_SIGNATURE_TTL,
) -> bool:
    """验网关签名 —— ** 「这头是不是网关发的」**。

    ⚠️ ** ⚠️ ⚠️ 三道检查 **——
    ```
    ① 密钥对不对    —— hmac.compare_digest，**不做**时序攻击
    ② 过期了没      —— 超过 TTL 一律拒绝
    ③ 格式对不对    —— 时间戳必须是整数
    ```

    ⚠️ ** payload 的格式必须跟组装仓**一模一样 **——
    ** ** **`{user_id}:{roles}:{ts}`** **，
    ** ** ** 差一个字符就验不过 **。

    Args:
        headers: 网关头
        secret: 网关密钥
        ttl_seconds: 签名有效期（秒）

    Returns:
        有效返回 `True`
    """
    if not secret:
        #  ** ⚠️ 没配密钥 **⇒ ** ** ** 谁都签不了 **⇒ ** ** ** 全部拒绝 **。
        return False

    try:
        ts = int(headers.timestamp)
    except (TypeError, ValueError):
        return False

    #  ** ⚠️ 过期 **——
    #   ** ** ** ** 差太多也要拒绝 **（** 防止时钟偏移被利用 **）。
    if abs(int(time.time()) - ts) > ttl_seconds:
        return False

    payload = f"{headers.user_id}:{headers.roles}:{headers.timestamp}"
    expected = hmac.new(
        secret.encode("utf8"),
        payload.encode("utf8"),
        sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, headers.signature or "")
