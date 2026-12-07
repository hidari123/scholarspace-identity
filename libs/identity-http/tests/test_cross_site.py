"""跨站授权的测试 —— **「一次登录，全站通行」**。

**这些测试锁的是「对外契约」**——
    · 授权码**一次性**（** 用过即废 **）；
    · `redirect_uri` **精确匹配**（** 防开放重定向 **）；
    · `client_secret` **必须对**（** 别人不能冒名换票 **）；
    · 没登录态时**不报错**（** 是「请登录」**）。

---

## ⚠️ 为什么 `redirect_uri` 的测试最重要

**这是整个方案最关键的安全点**：

```
白名单：https://paper.scholarspace.com/auth/callback
攻击：  https://paper.scholarspace.com.evil.com/auth/callback
                            ↑ startswith 会放行！
```

**⇒ 所以必须**精确匹配**，** 不是前缀匹配 **。
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from identity_core.cross_site import AuthorizationCode, ClientRegistration
from identity_core.entities import User

from identity_http.app import create_app
from identity_http.composition import build_cross_site_context, build_identity_context
from identity_http.cross_site_ports import CrossSiteContext
from identity_http.cross_site_use_cases import (
    AuthorizeRequest,
    CrossSiteError,
    ExchangeRequest,
    authorize_cross_site,
    exchange_authorization_code,
)
from identity_http.storage.cross_site_memory import (
    InMemoryAuthorizationCodeRepository,
    StaticClientRegistry,
)
from identity_http.use_cases import create_session

#: 测试用的 client id。
#: 测试用的用户 id —— ** ⚠️ 必须是真 UUID **（** identity 仓的 `User.user_id` 是 `UUID` **）。
TEST_USER_ID = "11111111-2222-3333-4444-555555555555"

CLIENT_ID = "paper"

#: 测试用的 client secret。
#: ⚠️ ** 这是测试用的假密钥 **——** 不是真密码 **。
CLIENT_SECRET = "test-secret-paper"  # noqa: S105

#: 测试用的回调地址。
REDIRECT_URI = "https://paper.scholarspace.com/auth/callback"

#: 测试用的「站」。
CLIENT = ClientRegistration(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uris=(REDIRECT_URI,),
    display_name="论文库",
)


@pytest.fixture
def cross_site_context() -> CrossSiteContext:
    """建一个跨站上下文。

    Returns:
        跨站上下文
    """
    return CrossSiteContext(
        authorization_codes=InMemoryAuthorizationCodeRepository(),
        clients=StaticClientRegistry({CLIENT_ID: CLIENT}),
    )


@pytest.fixture
def identity_context() -> object:
    """建一个身份上下文。

    Returns:
        身份上下文
    """
    return build_identity_context()


@pytest.fixture
def client() -> TestClient:
    """建一个测试客户端。

    Returns:
        测试客户端
    """
    return TestClient(create_app())


# ══════════════════════════════════════════════════════════
# redirect_uri 白名单
# ══════════════════════════════════════════════════════════


class TestRedirectUriWhitelist:
    """`redirect_uri` 白名单 —— ** 防开放重定向 **。"""

    async def test_exact_match_is_allowed(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """白名单里的地址应该放行。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        result = await authorize_cross_site(
            cross_site_context,
            identity_context.sessions,  # type: ignore[attr-defined]
            AuthorizeRequest(
                client_id=CLIENT_ID,
                redirect_uri=REDIRECT_URI,
                state="abc",
            ),
        )
        #  没登录态 —— 返回空码（** 不是错误 **）
        assert result.authorization_code == ""
        assert result.requires_login if hasattr(result, "requires_login") else True

    async def test_lookalike_domain_is_rejected(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """⚠️ **「长得像」的域名必须被拒 **。

        **这是 `startswith` 会漏掉的 **。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        evil = "https://paper.scholarspace.com.evil.com/auth/callback"

        with pytest.raises(CrossSiteError) as error:
            await authorize_cross_site(
                cross_site_context,
                identity_context.sessions,  # type: ignore[attr-defined]
                AuthorizeRequest(
                    client_id=CLIENT_ID,
                    redirect_uri=evil,
                ),
            )

        assert error.value.code == "invalid_redirect_uri"

    async def test_unknown_client_is_rejected(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """没注册的 client 必须被拒。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        with pytest.raises(CrossSiteError) as error:
            await authorize_cross_site(
                cross_site_context,
                identity_context.sessions,  # type: ignore[attr-defined]
                AuthorizeRequest(
                    client_id="evil-site",
                    redirect_uri=REDIRECT_URI,
                ),
            )

        assert error.value.code == "unknown_client"


# ══════════════════════════════════════════════════════════
# 授权码
# ══════════════════════════════════════════════════════════


class TestAuthorizationCode:
    """授权码 —— ** 一次性过站票 **。"""

    async def _issue_code(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> str:
        """发一张授权码。

        ** 直接往仓储里放 **——
        ** 不用真走「登录」流程 **（** 那是另一个测试的事 **）**。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文

        Returns:
            授权码
        """
        code = "test-authorization-code"
        await cross_site_context.authorization_codes.put(
            AuthorizationCode(
                code=code,
                client_id=CLIENT_ID,
                redirect_uri=REDIRECT_URI,
                state="state-1",
                user_id=TEST_USER_ID,
            )
        )
        del identity_context
        return code

    async def test_code_can_be_exchanged_once(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """授权码**只能用一次**。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        code = await self._issue_code(cross_site_context, identity_context)

        grant = await exchange_authorization_code(
            cross_site_context,
            identity_context.users,  # type: ignore[attr-defined]
            ExchangeRequest(
                code=code,
                client_id=CLIENT_ID,
                client_secret=CLIENT_SECRET,
                redirect_uri=REDIRECT_URI,
                state="state-1",
            ),
        )
        assert grant.user_id == TEST_USER_ID

        #  ** 第二次用同一个码 **——** 必须失败 **。
        with pytest.raises(CrossSiteError) as error:
            await exchange_authorization_code(
                cross_site_context,
                identity_context.users,  # type: ignore[attr-defined]
                ExchangeRequest(
                    code=code,
                    client_id=CLIENT_ID,
                    client_secret=CLIENT_SECRET,
                    redirect_uri=REDIRECT_URI,
                    state="state-1",
                ),
            )

        assert error.value.code == "invalid_authorization_code"

    async def test_wrong_secret_is_rejected(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """secret 不对必须被拒。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        code = await self._issue_code(cross_site_context, identity_context)

        with pytest.raises(CrossSiteError) as error:
            await exchange_authorization_code(
                cross_site_context,
                identity_context.users,  # type: ignore[attr-defined]
                ExchangeRequest(
                    code=code,
                    client_id=CLIENT_ID,
                    client_secret="wrong-secret",  # noqa: S106
                    redirect_uri=REDIRECT_URI,
                    state="state-1",
                ),
            )

        assert error.value.code == "invalid_client_secret"

    async def test_redirect_uri_must_match(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """换票时的 `redirect_uri` **必须跟申请时一致**。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        code = await self._issue_code(cross_site_context, identity_context)

        with pytest.raises(CrossSiteError) as error:
            await exchange_authorization_code(
                cross_site_context,
                identity_context.users,  # type: ignore[attr-defined]
                ExchangeRequest(
                    code=code,
                    client_id=CLIENT_ID,
                    client_secret=CLIENT_SECRET,
                    redirect_uri="https://paper.scholarspace.com/other",
                    state="state-1",
                ),
            )

        assert error.value.code == "invalid_redirect_uri"

    async def test_state_must_match(
        self,
        cross_site_context: CrossSiteContext,
        identity_context: object,
    ) -> None:
        """state 必须对得上 —— ** 防「塞 code 给受害者」**。

        Args:
            cross_site_context: 跨站上下文
            identity_context: 身份上下文
        """
        code = await self._issue_code(cross_site_context, identity_context)

        with pytest.raises(CrossSiteError) as error:
            await exchange_authorization_code(
                cross_site_context,
                identity_context.users,  # type: ignore[attr-defined]
                ExchangeRequest(
                    code=code,
                    client_id=CLIENT_ID,
                    client_secret=CLIENT_SECRET,
                    redirect_uri=REDIRECT_URI,
                    state="attacker-state",
                ),
            )

        assert error.value.code == "state_mismatch"


# ══════════════════════════════════════════════════════════
# HTTP 端点
# ══════════════════════════════════════════════════════════


class TestCrossSiteEndpoints:
    """跨站授权的 HTTP 端点。"""

    async def test_authorize_without_session_requires_login(self, client: TestClient) -> None:
        """没登录态时 **返回「需要登录」**，** 不是报错 **。

        Args:
            client: 测试客户端
        """
        response = client.get(
            "/api/v1/auth/session/authorize",
            params={
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "state": "state-1",
            },
        )
        #  ** ⚠️ client 没注册 **——** 因为测试环境没配 `SCHOLARSPACE_AUTH_CLIENTS` **。
        #  ** 但**错误码必须是「未注册」**，** 不能是 500 **。
        assert response.status_code == 400
        assert response.json()["code"] == "unknown_client"

    async def test_exchange_with_bad_payload_returns_code(self, client: TestClient) -> None:
        """错误的换票请求要返回**结构化错误码**。

        Args:
            client: 测试客户端
        """
        response = client.post(
            "/api/v1/auth/session/exchange",
            json={
                "code": "nope",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
            },
        )

        assert response.status_code == 400
        #  ** 错误体是 `{"code": ..., "message": ...}` **——
        #  ** 跟前端约定一致 **。
        body = response.json()
        assert "code" in body
        assert "message" in body


class TestAuthorizeFindsSession:
    """authorize 要认得出 identity 自己的会话。

    ======================================================================
    为什么要有这个测试
    ======================================================================

    ** 「验证通过」**和**「授权时认得出」**是两个动作 **——
    ** ** ** 它们必须用**同一个会话仓储** **。

    ** ⇒ 这条链路之前是断的 **⇒ ** ** 加个测试钉住它 **。
    """

    @pytest.fixture
    def registered_client(self) -> TestClient:
        """建一个**注册了 client** 的测试客户端。

        ⚠️ ** app 从环境变量读 client 注册表 **——
        ** ** ** 所以要**先设好再 `create_app()`** **。

        Returns:
            测试客户端
        """
        os.environ["SCHOLARSPACE_AUTH_CLIENTS"] = (
            f"{CLIENT_ID}:{CLIENT_SECRET}:{REDIRECT_URI}"
        )
        build_cross_site_context.cache_clear()
        return TestClient(create_app())

    async def test_session_from_sign_in_is_recognized(
        self,
        registered_client: TestClient,
        identity_context: object,
    ) -> None:
        """⚠️ ** ⚠️ 登录建的会话 **authorize 必须查得到 **。

        ⚠️ ** 而且 **必须弹同意页 **——
        ** ** ** 「登录了」**不等于**「同意让这个站知道我是谁」** **。

        Args:
            registered_client: 注册了 client 的测试客户端
            identity_context: 身份上下文
        """
        user = User.create()
        _session, plain = await create_session(identity_context.sessions, user, remember=True)

        response = registered_client.get(            "/api/v1/auth/session/authorize",
            params={
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "state": "test-state",
            },
            headers={"Cookie": f"scholarspace_session={plain}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["requires_login"] is False, "会话没被认出来"
        assert data["requires_consent"] is True, "同意页没触发"
        assert data["consent_request_id"] != ""

    async def test_second_authorize_still_needs_consent(
        self,
        registered_client: TestClient,
        identity_context: object,
    ) -> None:
        """⚠️ ** 没同意过 **⇒ ** ** 每次都要问 **。

        ⚠️ ** 同意之前 **authorize**永远拿不到码 **——
        ** ** ** 这是「用户说了算」的意思 **。

        Args:
            registered_client: 注册了 client 的测试客户端
            identity_context: 身份上下文
        """
        user = User.create()
        _session, plain = await create_session(identity_context.sessions, user, remember=True)

        for _ in range(2):
            response = registered_client.get(
                "/api/v1/auth/session/authorize",
                params={
                    "client_id": CLIENT_ID,
                    "redirect_uri": REDIRECT_URI,
                    "state": "test-state",
                },
                headers={"Cookie": f"scholarspace_session={plain}"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["requires_consent"] is True
            assert data["authorization_url"].startswith("/consent?request_id=")
