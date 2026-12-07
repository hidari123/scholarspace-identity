"""请求相关的工具 —— ** 取客户端 IP **。

=====================================================================
⚠️ 为什么不能直接信 `X-Forwarded-For`
=====================================================================

** authentik 的警告 **（[Hardening](https://docs.goauthentik.io/security/security-hardening/)）：
> 「`TRUSTED_PROXY_CIDRS` 决定哪些来源地址可以设置 `X-Forwarded-For` 这类代理头。
> ** 它默认是 loopback 加所有私有网段，比大多数部署需要的宽**。
> ** 任何能从这些网段直连的不可信客户端，都能伪造自己的客户端 IP **，
> ** 这会同时 undermine 信誉策略、GeoIP 策略、会话绑定和审计日志的准确性 **。」

** ⇒ 所以只有「直连来源是受信任代理」时，才读 `X-Forwarded-For`**。
"""

from __future__ import annotations

import ipaddress
import os

from fastapi import Request

__all__ = ["client_ip", "is_trusted_proxy"]

#: 受信任的代理网段 —— ** 从环境变量读 **。
#:
#: ** ⚠️ 默认只信 loopback **——
#: ** ** 不像 authentik 那样默认带所有私有网段 **，
#: ** ** 因为那太宽了 **。
_TRUSTED_PROXIES = os.environ.get("TRUSTED_PROXY_CIDRS", "127.0.0.1/32,::1/128")


def _parse_networks() -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """解析受信任代理网段。

    Returns:
        网段列表
    """
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in _TRUSTED_PROXIES.split(","):
        candidate = entry.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            #  ** 配错了就跳过 **——** 不该让整个服务起不来 **。
            continue
    return tuple(networks)


_NETWORKS = _parse_networks()


def is_trusted_proxy(ip: str) -> bool:
    """这个 IP 是不是受信任的代理。

    Args:
        ip: 直连来源的 IP

    Returns:
        是返回 `True`
    """
    if not ip:
        return False

    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False

    return any(address in network for network in _NETWORKS)


def client_ip(request: Request) -> str:
    """取客户端 IP。

    ** ⚠️ 只有直连来源是受信任代理时，才读 `X-Forwarded-For`**——
    ** ** 否则攻击者能自己伪造 IP，限流就形同虚设 **。

    Args:
        request: HTTP 请求

    Returns:
        客户端 IP（** 取不到返回空串 **）
    """
    direct = request.client.host if request.client else ""

    if not is_trusted_proxy(direct):
        #  ** 直连的不是代理 **——
        #   ** ** 头里的东西不可信，** 直接用直连 IP **。
        return direct

    #  ** 受信任代理转过来的 **——
    #   ** `X-Forwarded-For` 是「客户端, 代理1, 代理2」**，
    #   ** ** 第一个才是真正的客户端 **。
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first

    return direct
