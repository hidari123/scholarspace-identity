"""FastAPI 应用工厂。

⚠️ 用**工厂函数**而不是模块级 app 实例 ——
   测试时可以建多个隔离的实例，依赖覆盖互不干扰。
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from identity_http.routers import (
    auth,
    cross_site,
    identity_auth,
    identity_cross_site,
    identity_logout,
    identity_providers,
)

__all__ = ["create_app"]

#: 日志器。
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """生命周期钩子。

    ⚠️ 这里放启动/关闭时的资源初始化。
       生产环境要在这里连数据库、检查配置（微信密钥等）。

    Args:
        app: 应用实例（目前不用，但 FastAPI 要求这个签名）
    """
    del app  # ⚠️ 显式标记未使用 —— 避免 ARG001 告警
    yield


def create_app(**kwargs: Any) -> FastAPI:
    """创建 FastAPI 应用。

    Args:
        kwargs: 传给 FastAPI 构造函数的参数

    Returns:
        应用实例
    """
    app = FastAPI(
        title="scholarspace-identity",
        description="scholarspace 登录注册服务",
        version="0.1.0",
        lifespan=_lifespan,
        **kwargs,
    )

    app.include_router(auth.router)
    #  ** 跨站会话 **——
    #   ** 「一次登录，全站通行」的站这侧 **。
    app.include_router(cross_site.router)
    #  ** 身份侧 **——
    #   ** identity 自己的会话 + 应用门户 **。
    app.include_router(identity_auth.router)
    #  ** 跨站换票（身份侧）**——
    #   ** 「一次登录，全站通行」的 identity 这侧 **。
    app.include_router(identity_cross_site.router)
    #  ** 退出传播 **——
    #   ** 「你在 A 站退出，B 站也要退」**。
    app.include_router(identity_logout.router)
    #  ** 第三方授权 + 验证码 + 找回密码 **。
    app.include_router(identity_providers.router)

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next: Any) -> Any:
        """加安全响应头。

        ⚠️ `Referrer-Policy` 最关键 ——
        ** 我们的回调 URL 带 `code`（`/auth/callback?code=xxx`），
        ** 如果页面里有外链，`Referer` 头会把 code 泄露出去 **。

        ⇒ authentik 的建议：
        > 「`Referrer-Policy: strict-origin-when-cross-origin` 或更严，
        > ** 这样带 token 的 flow URL 不会从 referrer 泄露**。」

        Args:
            request: 请求对象
            call_next: 下一个处理器

        Returns:
            响应
        """
        response = await call_next(request)

        #  ⚠️ 跨域时只发 origin，不发完整 URL ——
        #   ** 这样 `?code=xxx` 不会跟着 Referer 跑到第三方去 **。
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        #  ** 不许被嵌进 iframe **（** 防点击劫持 **）。
        response.headers.setdefault("X-Frame-Options", "DENY")
        #  ** 浏览器不要猜 MIME 类型 **（** 防 MIME 嗅探攻击 **）。
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        #  ** 授权端点不该被缓存 **（** `code` 是敏感的一次性凭证 **）。
        if "code=" in request.url.query or "/session/" in request.url.path:
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("Pragma", "no-cache")

        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        """把 HTTPException 变成统一形状的响应。

        ⚠️ ** 前端按 `code` 显示话术 **——
        ** ** 形状不一致的话前端会 fallback 到「服务出错了」**。

        ⚠️ ** `detail` 可能是两种形状 **——
        · ** dict **—— ** 我们自己抛的（** 带 `code` **）** → 直接展开 **；
        · ** 字符串 **—— ** FastAPI / 校验器抛的 ** → 包成 `server_error` **。

        Args:
            request: 请求对象
            exc: 异常

        Returns:
            JSON 响应
        """
        del request  #  ⚠️ 当前用不到，但签名要留着

        #  ⚠️ `exc.detail` 的类型是 `Any`，
        #   ** FastAPI 的 stub 把它标成了 `str | dict` **，
        #   ** mypy 收窄后 `else` 分支就成了死代码 **。
        #  ** ⇒ 这里显式声明成 `Any` **，** 让 isinstance 判断有意义 **。
        detail: Any = exc.detail
        if isinstance(detail, dict):
            code = str(detail.get("code", "server_error"))
            message = str(detail.get("message", ""))
        else:
            code = "server_error"
            message = str(detail)

        return JSONResponse(
            status_code=exc.status_code,
            content={"code": code, "message": message},
            #  ⚠️ 必须把原始 headers 带过来 —— 不然 `Retry-After` 会丢。
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """校验失败 —— ** 422 **。

        ⚠️ ** Pydantic 的 422 返回的是数组 **，
        ** ** 前端读 `body.code` 会读不到 **。

        Args:
            request: 请求对象
            exc: 异常

        Returns:
            JSON 响应
        """
        del request  #  ⚠️ 当前用不到，但签名要留着

        details = [
            {
                "field": ".".join(str(part) for part in error.get("loc", ())),
                "message": str(error.get("msg", "")),
            }
            for error in exc.errors()
        ]

        return JSONResponse(
            status_code=422,
            content={
                "code": "invalid_request",
                "message": "请求参数不合法",
                "details": details,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """兜底的异常处理 —— ** 保证错误体形状一致 **。

        ⚠️ ** 前端按 `code` 显示话术 **——
        ** ** 形状不一致的话前端会 fallback 到「服务出错了」**。

        Args:
            request: 请求对象
            exc: 异常

        Returns:
            JSON 响应
        """
        del request  #  ⚠️ 当前用不到，但签名要留着
        logger.exception("未捕获的异常：%s", exc)

        return JSONResponse(
            status_code=500,
            content={"code": "server_error", "message": "服务出错了，请稍后再试"},
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        """健康检查。"""
        return {"status": "ok"}

    return app
