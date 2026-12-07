"""同意流程的测试 —— ** 「要不要同意」**。

**这些测试锁的是「对外契约」**——
    · ** 没同意过 **⇒ ** ** 授权流程**挂起** **；
    · ** 同意过 **⇒ ** ** 直接发码 **；
    · ** 同意记录**能撤回 **；
    · ** 增量同意 **——** ** 只问「多出来的」那部分 **。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from identity_core.consent import ConsentGrant, ConsentRequest

from identity_http.consent import (
    ConsentRepository,
    ConsentRequestInput,
    build_consent_request,
    check_consent,
    grant_consent,
    revoke_consent,
)
from identity_http.storage.consent_memory import InMemoryConsentRepository


class TestConsentCheck:
    """同意检查。"""

    async def test_first_time_needs_consent(self) -> None:
        """⚠️ ** 没同意过 **⇒ ** ** 要问 **。"""
        repository = InMemoryConsentRepository()

        result = await check_consent(
            repository,
            client_id="paper",
            user_id="user-1",
        )

        assert result.needs_consent is True
        assert result.request is None

    async def test_granted_means_no_consent_needed(self) -> None:
        """⚠️ ** 同意过 **⇒ ** ** 不用再问 **。"""
        repository = InMemoryConsentRepository()
        await repository.save_grant(
            ConsentGrant(client_id="paper", user_id="user-1", scopes=("profile", "email")),
        )

        result = await check_consent(
            repository,
            client_id="paper",
            user_id="user-1",
            scopes=("profile", "email"),
        )

        assert result.needs_consent is False
        assert result.grant is not None

    async def test_incremental_consent_asks_only_for_new_scope(self) -> None:
        """⚠️ ** ⚠️ 增量同意 **。

        ** ** 已经同意过 `profile` **，
        ** ** ** 再申请 `profile` **⇒ ** ** 不用再问 **；
        ** ** ** 申请 `profile + email` **⇒ ** ** ** 要再问一次 **。
        """
        repository = InMemoryConsentRepository()
        await repository.save_grant(
            ConsentGrant(client_id="paper", user_id="user-1", scopes=("profile",)),
        )

        same = await check_consent(
            repository,
            client_id="paper",
            user_id="user-1",
            scopes=("profile",),
        )
        assert same.needs_consent is False

        more = await check_consent(
            repository,
            client_id="paper",
            user_id="user-1",
            scopes=("profile", "email"),
        )
        assert more.needs_consent is True

    async def test_revoked_grant_needs_consent_again(self) -> None:
        """⚠️ ** 撤回之后 **⇒ ** ** 要重新问 **。"""
        repository = InMemoryConsentRepository()
        await repository.save_grant(
            ConsentGrant(client_id="paper", user_id="user-1", scopes=("profile",)),
        )

        assert await revoke_consent(repository, client_id="paper", user_id="user-1") is True

        result = await check_consent(
            repository,
            client_id="paper",
            user_id="user-1",
            scopes=("profile",),
        )
        assert result.needs_consent is True


class TestConsentDecision:
    """同意 / 拒绝。"""

    async def test_grant_stores_the_record(self) -> None:
        """⚠️ ** 同意 **⇒ ** ** 存一条记录 **。"""
        repository = InMemoryConsentRepository()
        request = build_consent_request(
            ConsentRequestInput(
                client_id="paper",
                user_id="user-1",
                redirect_uri="http://127.0.0.1:3113/callback",
                state="xyz",
            ),
        )
        await repository.put_request(request)

        await grant_consent(repository, request_id=request.request_id, granted=True)

        grant = await repository.get_grant("paper", "user-1")
        assert grant is not None
        assert grant.is_active() is True

    async def test_reject_does_not_store(self) -> None:
        """⚠️ ** 拒绝 **⇒ ** ** **不存记录 **。"""
        repository = InMemoryConsentRepository()
        request = build_consent_request(
            ConsentRequestInput(
                client_id="paper",
                user_id="user-1",
                redirect_uri="http://127.0.0.1:3113/callback",
            ),
        )
        await repository.put_request(request)

        await grant_consent(repository, request_id=request.request_id, granted=False)

        assert await repository.get_grant("paper", "user-1") is None

    async def test_request_is_single_use(self) -> None:
        """⚠️ ** 同意请求是一次性的 **。

        ** ** ** 用过了就没了 **，
        ** ** ** ** 同一个请求**不能同意两次 **。
        """
        repository = InMemoryConsentRepository()
        request = build_consent_request(
            ConsentRequestInput(
                client_id="paper",
                user_id="user-1",
                redirect_uri="http://127.0.0.1:3113/callback",
            ),
        )
        await repository.put_request(request)

        await grant_consent(repository, request_id=request.request_id, granted=True)

        with pytest.raises(ValueError):
            await grant_consent(repository, request_id=request.request_id, granted=True)

    async def test_unknown_request_raises(self) -> None:
        """⚠️ ** 不存在的请求 **⇒ ** ** 报错 **。

        Args:
            无
        """
        repository = InMemoryConsentRepository()

        with pytest.raises(ValueError):
            await grant_consent(repository, request_id="no-such-request", granted=True)


class TestConsentRequestModel:
    """同意请求模型。"""

    def test_expired_request(self) -> None:
        """⚠️ ** 过期了 **⇒ ** ** 不能再用 **。"""
        request = ConsentRequest(
            request_id="r1",
            client_id="paper",
            user_id="user-1",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        assert request.is_expired() is True

    def test_covers_checks_subset(self) -> None:
        """⚠️ ** `covers` 看的是「是不是子集」 **。"""
        grant = ConsentGrant(
            client_id="paper",
            user_id="user-1",
            scopes=("profile", "email"),
        )

        assert grant.covers(("profile",)) is True
        assert grant.covers(("profile", "email")) is True
        assert grant.covers(("profile", "email", "roles")) is False


class TestConsentRepositoryProtocol:
    """仓储契约。"""

    def test_memory_impl_satisfies_protocol(self) -> None:
        """⚠️ ** 内存实现要满足端口 **。"""
        assert isinstance(InMemoryConsentRepository(), ConsentRepository)
