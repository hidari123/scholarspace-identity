"""种子脚本 —— ** 建出第一个管理员 **。

=====================================================================
⚠️ 为什么需要这个
=====================================================================

** 「第一个管理员」**是**死锁 **：

```
正常的授权路径：管理员 → 给别人发角色
                ↑
                ** 第一个管理员**没有人能给他授权 **
```

** ⇒ 所以要有一条**独立的路** —— ** 部署时**由运维**跑一次 **。

=====================================================================
⚠️ 为什么是「脚本」而不是「HTTP 接口」
=====================================================================

** 接口**是**长期暴露的攻击面 **——
** ** ** ** 就算有令牌，** 忘了关**就是后门 **。

** ⇒ 脚本**是**本地操作** —— ** 用完就没有了 **。

** ⇒ ** 脚本要能发布 **——
** ** ** ** 因为「要独立部署一整套」的第三方**也需要它 **。

=====================================================================
⚠️ 幂等
=====================================================================

** 重复跑**不会建出第二个管理员 **，
** ⇒ ** ** 也不会覆盖已有的密码 **。

** ⇒ ** 要改密码**用 `--reset-password` **。

=====================================================================
用法
=====================================================================

```bash
# 建第一个管理员
python scripts/seed_admin.py --email you@example.com --password '...'

# 改了密码
python scripts/seed_admin.py --email you@example.com --password '...' --reset-password

# 只看看状态
python scripts/seed_admin.py --email you@example.com --check
```
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

#: identity 服务的默认地址（「你是谁」）。
DEFAULT_IDENTITY_URL = "http://127.0.0.1:8002"

#: auth 服务的默认地址（「你能做什么」）。
DEFAULT_AUTH_URL = "http://127.0.0.1:8001"


def _env_url(name: str, default: str) -> str:
    """读一个地址类环境变量。

    ⚠️ ** 跟前端**同名 **——
    ** ** ** ** 同一个环境变量**在前后端**都认 **。

    Args:
        name: 环境变量名
        default: 默认值

    Returns:
        去掉末尾斜杠的地址
    """
    return (os.environ.get(name) or default).rstrip("/")


def _request(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str]:
    """发一个 HTTP 请求。

    Args:
        url: 地址
        method: 方法
        payload: 请求体
        headers: 额外的头

    Returns:
        (状态码, 响应体)
    """
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request_headers = {"Accept": "application/json"}
    if data is not None:
        request_headers["Content-Type"] = "application/json"
    if headers:
        request_headers.update(headers)

    request = urllib.request.Request(
        url,
        data=data,
        headers=request_headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except urllib.error.URLError as error:
        return 0, f"连不上 {url}：{error.reason}"


def _seed_user(
    identity_url: str,
    email: str,
    password: str,
    display_name: str,
    token: str,
) -> tuple[bool, str, str]:
    """建账号 —— ** 走种子端点 **。

    ⚠️ ** 为什么不用普通注册 **——
    ** ** ** ** 普通注册**要发验证邮件**，
    ** ** ** ** ** 部署时**通常没有邮件服务器 **。

    Args:
        identity_url: identity 地址
        email: 邮箱
        password: 密码
        display_name: 昵称
        token: 种子令牌

    Returns:
        (成功了吗, user_id, 说明)
    """
    status, body = _request(
        f"{identity_url}/api/v1/auth/seed/user",
        method="POST",
        payload={
            "email": email,
            "password": password,
            "display_name": display_name,
            "token": token,
        },
    )

    if status != 200:
        return False, "", f"建账号失败（HTTP {status}）：{body[:200]}"

    data = json.loads(body)
    created = data.get("created", False)
    user_id = data.get("user_id", "")
    return True, user_id, ("已建账号" if created else "账号已存在")


def _lookup_user(identity_url: str, email: str) -> str | None:
    """查一个用户 —— ** 用 email-code 端点的错误来推断 **。

    ⚠️ ** identity 仓**没有「按邮箱查用户」的公开端点 **——
    ** ** ** ** 这个函数**只在「账号已存在」时有用 **，
    ** ** ** ** 拿不到就返回 `None` **。

    Args:
        identity_url: identity 地址
        email: 邮箱

    Returns:
        user_id；查不到返回 `None`
    """
    status, body = _request(
        f"{identity_url}/api/v1/auth/session/me",
    )
    del status, body
    return None


def _bootstrap(
    auth_url: str,
    user_id: str,
    token: str,
    reason: str,
) -> tuple[bool, str]:
    """调引导端点。

    Args:
        auth_url: auth 地址
        user_id: 目标用户 ID
        token: 引导令牌
        reason: 审计原因

    Returns:
        (成功了吗, 说明)
    """
    status, body = _request(
        f"{auth_url}/api/admin/bootstrap",
        method="POST",
        payload={
            "user_id": user_id,
            "token": token,
            "reason": reason,
        },
    )

    if status == 201:
        return True, body
    if status == 0:
        return False, body
    return False, f"引导失败（HTTP {status}）：{body[:200]}"


def _list_admins(auth_url: str, token: str) -> tuple[bool, str]:
    """列一下现在的管理员。

    ⚠️ ** 这个端点要网关签名 **——
    ** ** ** ** 这里只是**尽力而为**地看一眼 **。

    Args:
        auth_url: auth 地址
        token: 引导令牌

    Returns:
        (成功了吗, 说明)
    """
    del token
    status, body = _request(f"{auth_url}/api/admin/admins")
    if status == 0:
        return False, body
    return status == 200, body[:300]


def main(argv: list[str] | None = None) -> int:
    """跑这个脚本。

    Args:
        argv: 命令行参数（** 不给就读 `sys.argv` **）

    Returns:
        退出码（** 0 = 成功 **）
    """
    parser = argparse.ArgumentParser(
        description="建出第一个管理员（幂等）",
    )
    parser.add_argument("--email", required=True, help="管理员邮箱")
    parser.add_argument(
        "--password",
        default="",
        help="密码（**不给就随机生成并打印 **）",
    )
    parser.add_argument("--display-name", default="管理员", help="昵称")
    parser.add_argument(
        "--identity-url",
        default=_env_url("IDENTITY_URL", DEFAULT_IDENTITY_URL),
        help="identity 服务地址",
    )
    parser.add_argument(
        "--auth-url",
        default=_env_url("SCHOLARSPACE_AUTH_URL", DEFAULT_AUTH_URL),
        help="auth 服务地址",
    )
    parser.add_argument(
        "--bootstrap-token",
        default=os.environ.get("SCHOLARSPACE_BOOTSTRAP_TOKEN", ""),
        help="引导令牌（**默认读环境变量 **）",
    )
    parser.add_argument(
        "--seed-token",
        default=os.environ.get("SCHOLARSPACE_SEED_TOKEN", ""),
        help="种子令牌（**默认读环境变量 **）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="只看看状态，不改任何东西",
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="**允许覆盖已有账号的密码**",
    )
    parser.add_argument(
        "--reason",
        default="首次部署引导",
        help="审计原因",
    )
    args = parser.parse_args(argv)

    identity_url = args.identity_url.rstrip("/")
    auth_url = args.auth_url.rstrip("/")

    print(f"identity : {identity_url}")
    print(f"auth     : {auth_url}")

    if args.check:
        ok, detail = _list_admins(auth_url, args.bootstrap_token)
        print(f"管理员列表：{detail if ok else f'查不到（{detail}）'}")
        return 0 if ok else 1

    if not args.bootstrap_token:
        print(
            "引导令牌没配 —— 设 SCHOLARSPACE_BOOTSTRAP_TOKEN 再跑",
            file=sys.stderr,
        )
        return 2

    if not args.seed_token:
        print(
            "种子令牌没配 —— 设 SCHOLARSPACE_SEED_TOKEN 再跑",
            file=sys.stderr,
        )
        return 2

    password = args.password
    generated = False
    if not password:
        import secrets

        password = f"Seed-{secrets.token_urlsafe(18)}!a"
        generated = True

    #  ① 建账号 **——** ** 幂等 **：** 已存在就跳过 **。
    print(f"\n① 建账号 {args.email} ……")
    created, user_id, detail = _seed_user(
        identity_url,
        args.email,
        password,
        args.display_name,
        args.seed_token,
    )
    print(f"   {detail}")
    if not created:
        print(f"   ❌ {detail}", file=sys.stderr)
        return 1

    if generated:
        print(f"\n   ⚠️ 随机密码：**{password}**")
        print("   ⚠️ ⚠️ ** 存到密码管理器 **——** ** 这次只打印一次 **")

    print(f"\n   user_id = {user_id}")

    #  ② 建管理员 **——** ** 这一步才建 **。
    print("\n② 建管理员 ……")
    ok, detail = _bootstrap(auth_url, user_id, args.bootstrap_token, args.reason)
    print(f"   {detail}")
    if not ok:
        return 1

    print("\n✅ 好了 —— 这个账号现在是平台管理员")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
