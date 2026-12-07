"""访问控制的测试 —— ** Policy / Binding / 决策 **。

**这些测试锁的是「对外契约」**——
    · ** 没有绑定 **⇒ ** ** 放行 **（** authentik 的规则 **）；
    · ** 有 deny **⇒ ** ** 一票否决 **；
    · ** allowed_roles 空 **⇒ ** ** 不限制 **；
    · ** require **⇒ ** ** 挂起 **，** 不是拒绝 **。
"""

from __future__ import annotations

from identity_core.access import (
    AccessPolicy,
    PolicyBinding,
    PolicyEffect,
    evaluate_access,
)


class TestAccessPolicy:
    """访问策略。"""

    def test_no_allowed_roles_means_no_restriction(self) -> None:
        """⚠️ ** `allowed_roles` 空 = 不限制 **。

        ** ⇒ authentik 的规则 **：
        > 「应用没有绑定 policy 时，用户默认有访问权」。
        """
        policy = AccessPolicy(policy_id="p1")

        assert policy.evaluate(frozenset()) is PolicyEffect.ALLOW
        assert policy.evaluate(frozenset({"member"})) is PolicyEffect.ALLOW

    def test_allowed_roles_restricts(self) -> None:
        """⚠️ ** 有 `allowed_roles` **⇒ ** ** 只有这些角色能过 **。"""
        policy = AccessPolicy(policy_id="p1", allowed_roles=("member",))

        assert policy.evaluate(frozenset({"member"})) is PolicyEffect.ALLOW
        assert policy.evaluate(frozenset({"viewer"})) is PolicyEffect.DENY
        assert policy.evaluate(frozenset()) is PolicyEffect.DENY

    def test_denied_roles_vetoes(self) -> None:
        """⚠️ ** `denied_roles` 一票否决 **。"""
        policy = AccessPolicy(
            policy_id="p1",
            allowed_roles=("member", "viewer"),
            denied_roles=("viewer",),
        )

        assert policy.evaluate(frozenset({"member"})) is PolicyEffect.ALLOW
        #  ** ⚠️ viewer 在 allowed 里，** 但 denied 优先 **。
        assert policy.evaluate(frozenset({"viewer"})) is PolicyEffect.DENY
        assert policy.evaluate(frozenset({"member", "viewer"})) is PolicyEffect.DENY

    def test_required_bindings_require(self) -> None:
        """⚠️ ** 缺绑定是「require」**——** ** 不是「deny」**。"""
        policy = AccessPolicy(policy_id="p1", required_bindings=("group:x",))

        assert policy.evaluate(frozenset({"member"})) is PolicyEffect.REQUIRE


class TestPolicyBinding:
    """绑定。"""

    def test_disabled_binding_is_ignored(self) -> None:
        """⚠️ ** 停用的绑定不参与 **。"""
        binding = PolicyBinding(
            binding_id="b1",
            target_id="paper",
            policy=AccessPolicy(policy_id="p1", denied_roles=("member",)),
            enabled=False,
        )

        assert binding.evaluate(frozenset({"member"})) is PolicyEffect.ALLOW

    def test_target_id_is_kept(self) -> None:
        """⚠️ ** 绑定要知道「绑给谁」 **。"""
        binding = PolicyBinding(
            binding_id="b1",
            target_id="paper",
            policy=AccessPolicy(policy_id="p1"),
        )

        assert binding.target_id == "paper"


class TestEvaluateAccess:
    """访问决策。"""

    def test_no_bindings_allows(self) -> None:
        """⚠️ ** 没有绑定 **⇒ ** ** 放行 **。"""
        decision = evaluate_access(roles=frozenset(), bindings=())

        assert decision.allowed is True
        assert decision.effect is PolicyEffect.ALLOW

    def test_deny_wins_over_allow(self) -> None:
        """⚠️ ** ⚠️ deny 一票否决 **。

        ** ** ** 不管优先级多低 **。
        """
        bindings = (
            PolicyBinding(
                binding_id="b1",
                target_id="paper",
                policy=AccessPolicy(policy_id="allow-all"),
                priority=0,
            ),
            PolicyBinding(
                binding_id="b2",
                target_id="paper",
                policy=AccessPolicy(policy_id="deny-viewer", denied_roles=("viewer",)),
                priority=10,
            ),
        )

        decision = evaluate_access(roles=frozenset({"viewer"}), bindings=bindings)

        assert decision.allowed is False
        assert decision.effect is PolicyEffect.DENY
        assert decision.policy_id == "deny-viewer"

    def test_priority_order_matters_for_allow(self) -> None:
        """⚠️ ** 优先级小的先算 **。"""
        bindings = (
            PolicyBinding(
                binding_id="b2",
                target_id="paper",
                policy=AccessPolicy(policy_id="p2"),
                priority=10,
            ),
            PolicyBinding(
                binding_id="b1",
                target_id="paper",
                policy=AccessPolicy(policy_id="p1"),
                priority=0,
            ),
        )

        decision = evaluate_access(roles=frozenset(), bindings=bindings)

        assert decision.allowed is True
        assert decision.policy_id == "p1"

    def test_require_blocks_access(self) -> None:
        """⚠️ ** require **⇒ ** ** 不许进 **。

        ** ** 但**不是「拒绝」** **。
        """
        bindings = (
            PolicyBinding(
                binding_id="b1",
                target_id="paper",
                policy=AccessPolicy(policy_id="p1", required_bindings=("group:x",)),
            ),
        )

        decision = evaluate_access(roles=frozenset({"member"}), bindings=bindings)

        assert decision.allowed is False
        assert decision.effect is PolicyEffect.REQUIRE
        assert decision.missing == ("group:x",)

    def test_all_allow_grants_access(self) -> None:
        """⚠️ ** 全过 **⇒ ** ** 放行 **。"""
        bindings = (
            PolicyBinding(
                binding_id="b1",
                target_id="paper",
                policy=AccessPolicy(policy_id="p1", allowed_roles=("member",)),
            ),
        )

        decision = evaluate_access(roles=frozenset({"member"}), bindings=bindings)

        assert decision.allowed is True
