"""验证类流程的测试 —— ** 消除账号枚举 + MFA **。

**这些测试锁的是「对外契约」**——
    · ** 注册流程会挂在「发验证信」这一步 **——
      ** ** 挂起 ⇒ 不建会话 **；
    · ** 用户点链接回来才能继续 **；
    · ** 没验证完不许建用户 **；
    · ** TOTP 没给码就挂起 **。
"""

from __future__ import annotations

import pytest
from identity_core.entities import EmailAddress, User

from identity_flows import (
    EmailVerificationStage,
    FlowStatus,
    RequireVerifiedEmailStage,
    StageContext,
    TotpVerificationStage,
    get_email_verified_signup_flow,
    get_signin_mfa_flow,
    get_signup_flow,
    run_flow,
)


class TestEmailVerificationStage:
    """邮箱验证 Stage。"""

    def test_records_intent_and_pends(self) -> None:
        """⚠️ ** 发信后挂起 **——** 不建会话 **。"""
        context = StageContext(user=User.create(email=EmailAddress("a@example.com")))

        result = EmailVerificationStage().run(context)

        #  ** 挂起 **。
        assert result.ok is False
        assert result.pending_reason == "common.identity.error.check_email"
        #  ** 产出了「要发信」的意图 **。
        assert context.get("pending_verification_email") == "a@example.com"

    def test_requires_email(self) -> None:
        """⚠️ ** 没有邮箱就不行 **。"""
        context = StageContext(data={})

        result = EmailVerificationStage().run(context)

        assert result.ok is False
        assert result.pending_reason is not None


class TestRequireVerifiedEmailStage:
    """要求邮箱已验证。"""

    def test_unverified_email_pends(self) -> None:
        """⚠️ ** 没验证就挂起 **——** 不是失败 **。"""
        context = StageContext(user=User.create(email=EmailAddress("a@example.com")))

        result = RequireVerifiedEmailStage().run(context)

        assert result.ok is False
        assert result.pending_reason == "common.identity.error.email_not_verified"

    def test_verified_email_passes(self) -> None:
        """⚠️ ** 验证过了就过 **。"""
        context = StageContext(
            user=User.create(email=EmailAddress("a@example.com", verified=True)),
        )

        result = RequireVerifiedEmailStage().run(context)

        assert result.ok is True


class TestTotpVerificationStage:
    """TOTP 二次验证。"""

    def test_missing_code_pends(self) -> None:
        """⚠️ ** 没给码就挂起 **。"""
        context = StageContext()

        result = TotpVerificationStage().run(context)

        assert result.ok is False
        assert result.pending_reason == "common.identity.error.totp_required"

    def test_invalid_code_fails(self) -> None:
        """⚠️ ** 码不对就失败 **——** 不挂起 **。"""
        context = StageContext(data={"totp_code": "000000"})

        result = TotpVerificationStage().run(context)

        assert result.ok is False
        assert result.error == "common.identity.error.invalid_totp"

    def test_valid_code_passes(self) -> None:
        """⚠️ ** 校验通过就过 **。"""
        context = StageContext(data={"totp_code": "123456", "totp_verified": True})

        result = TotpVerificationStage().run(context)

        assert result.ok is True


class TestSignInMfaFlow:
    """含 MFA 的登录流程。"""

    def test_flow_pends_without_code(self) -> None:
        """⚠️ ** 流程会挂在「要 MFA」这一步 **。

        ** ⇒ 这就是 authentik 的「staged user」**——
        ** ** 用户还没「完全登录」**。
        """
        result = run_flow(get_signin_mfa_flow(), StageContext())

        assert result.status is FlowStatus.PENDING
        assert result.error == "common.identity.error.totp_required"


class TestEmailVerifiedSignupFlow:
    """邮箱验证版注册流程。"""

    def test_persists_across_two_runs(self) -> None:
        """⚠️ ** 流程分两次跑 **。

        ** 第一次挂起，** 第二次（验证之后）完成 **。

        ** ⇒ 这就是「验证之前不给会话」的机制 **。
        """
        flow = get_email_verified_signup_flow()
        context = StageContext(data={"email": "a@example.com", "password": "x" * 12})

        #  ** 第一次：挂起 **。
        first = run_flow(flow, context)
        assert first.status is FlowStatus.PENDING
        #  ** ⚠️ 用户对象在 `BindEmailStage` 之后就有了 **——
        #   ** ** 但**还没落库** **（** 落库是 application 层的事 **）**。
        #   ** ⇒ 「验证之前不给会话」靠的是**流程没跑完** **。
        assert first.user is not None
        #  ** 邮箱还没验证 **。
        assert first.user.email is not None
        assert first.user.email.verified is False

        #  ** 用户点链接回来 **——** 邮箱标记成已验证 **。
        context.user = User.create(email=EmailAddress("a@example.com", verified=True))
        context.set("pending_verification_email", "a@example.com")

        #  ** 第二次：从「发信」那一步**之后**接着跑 **。
        #  ** ⚠️ 不传 `resume_from` 的话会从头再跑 **，
        #  ** ** `EmailVerificationStage` 会再挂一次 **。
        second = run_flow(flow, context, resume_from="send_email_verification")
        assert second.status is FlowStatus.COMPLETED
        assert second.user is not None

    def test_display_name_is_carried_through(self) -> None:
        """⚠️ ** 昵称要带到用户上 **。

        ** ** 不带的话用户的昵称就没了 **。
        """
        flow = get_email_verified_signup_flow()
        context = StageContext(
            data={"email": "a@example.com", "password": "x" * 12, "display_name": "小明"},
        )

        result = run_flow(flow, context)

        assert result.status is FlowStatus.PENDING
        assert result.user is not None
        assert result.user.display_name == "小明"

    @pytest.mark.parametrize("method", ["email", "wechat", "google", "github", "sms"])
    def test_all_signup_flows_exist(self, method: str) -> None:
        """⚠️ ** 每个注册方式都有流程 **。"""
        assert get_signup_flow(method) is not None
