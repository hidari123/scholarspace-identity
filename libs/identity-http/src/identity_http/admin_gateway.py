"""网关验签的 FastAPI 依赖 —— ** identity 侧的那一份 **。

=====================================================================
⚠️ 为什么又写一遍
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
⚠️ 为什么管理端点用它
=====================================================================

** 「查审计」「查同意记录」「列账号」**这些都是**敏感数据 **——
** ** * ** ** 浏览器**直接调**要挡住 **。

** ⇒ ** 只有**拿着密钥**的一方（** 组装仓 **）**能调 **。
"""

from __future__ import annotations

import os
from typing import Annotated

from fastapi import Header, HTTPException, status

from identity_http.gateway import (
    GATEWAY_SECRET_ENV,
    GatewayHeaders,
    verify_gateway_signature,
)

__all__ = ["get_gateway_secret", "require_gateway_headers"]


def get_gateway_secret() -> str:
    """拿网关密钥。

    ⚠️ ** ⚠️ 没配 **⇒ ** ** 抛错 **——
    ** ** * ** ** 不是「用空字符串」**。
    ** ** * ** ** 空密钥**等于**没有鉴权 **。

    Returns:
        网关密钥

    Raises:
        RuntimeError: 密钥没配
    """
    secret = os.environ.get(GATEWAY_SECRET_ENV, "")
    if not secret:
        raise RuntimeError(f"网关密钥未配置：请设置环境变量 {GATEWAY_SECRET_ENV}")
    return secret


async def require_gateway_headers(
    x_scholar_user_id: Annotated[str | None, Header()] = None,
    x_scholar_roles: Annotated[str | None, Header()] = None,
    x_scholar_ts: Annotated[str | None, Header()] = None,
    x_scholar_sig: Annotated[str | None, Header()] = None,
) -> GatewayHeaders:
    """校验网关签名。

    ⚠️ ** 这是所有**管理端点**的依赖 **——
    ** ** * ** ** 签名不通过就 401 **，
    ** ** * * ** ** 请求根本进不了路由函数 **。

    Args:
        x_scholar_user_id: 用户 ID 头
        x_scholar_roles: 角色头
        x_scholar_ts: 时间戳头
        x_scholar_sig: 签名头

    Returns:
        已验签的网关头

    Raises:
        HTTPException: 签名缺失 / 无效 / 过期
    """
    user_id = x_scholar_user_id or ""
    roles = x_scholar_roles or ""
    timestamp = x_scholar_ts or ""
    signature = x_scholar_sig or ""

    if not signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "gateway_signature_missing", "message": "缺少网关签名"},
        )

    if not verify_gateway_signature(
        GatewayHeaders(
            user_id=user_id,
            roles=roles,
            timestamp=timestamp,
            signature=signature,
        ),
        secret=get_gateway_secret(),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "gateway_signature_invalid", "message": "网关签名无效"},
        )

    return GatewayHeaders(
        user_id=user_id,
        roles=roles,
        timestamp=timestamp,
        signature=signature,
    )
