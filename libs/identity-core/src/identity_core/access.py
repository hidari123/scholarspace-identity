"""访问控制 —— ** Policy / Binding / 决策 **。

=====================================================================
⚠️ 为什么要有这一层
=====================================================================

** authentik 的模型 **：
> 「Application 的 **bindings** 控制谁能访问它 **，
> ** 它的**设置**控制它在「应用面板」上长什么样**。」

** ⇒ 「能不能访问」和「长什么样」是**两件事** **。

** ⇒ 这一层只管「能不能访问」**。

=====================================================================
⚠️ 为什么要做成「可复用」的
=====================================================================

** 「谁能访问什么」**不止门户要用 **：
- ** ** 门户 **——** 决定显示哪些卡片 **；
- ** ** 跨站换票 **——** 决定能不能进那个站 **；
- ** ** 管理后台 **——** 决定能不能看某些页面 **。

** ⇒ 三处都要用 **⇒ ** ** 逻辑必须只写一遍 **。

=====================================================================
⚠️ Policy 的三种动作
=====================================================================

| 动作 | 含义 |
|---|---|
| ** `allow` ** | ** 放行 ** |
| ** `deny` ** | ** 拒绝 **（** 优先级最高 **）** |
| ** `require` ** | ** ** 还缺条件 **（** 比如「要绑定某个组」**）** |

** ⇒ ** `deny` 一票否决 **——** ** 「有 deny 就一定拒绝」**。
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

__all__ = [
    "AccessDecision",
    "AccessPolicy",
    "PolicyBinding",
    "PolicyEffect",
    "evaluate_access",
]


class PolicyEffect(enum.StrEnum):
    """策略的效果。"""

    #: 放行。
    ALLOW = "allow"
    #: 拒绝 —— ** 一票否决 **。
    DENY = "deny"
    #: ** 还缺条件 **——** 流程要挂起等用户补 **。
    REQUIRE = "require"


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    """一条访问策略。

    ⚠️ ** 「谁能用这个应用」**的规则 **。

    ⚠️ ** ⚠️ 语义 **：
    - ** `allowed_roles` 非空 **⇒ ** ** 只有这些角色能过 **；
    - ** `allowed_roles` 为空 **⇒ ** ** **没有任何角色限制 **（** 登录即可 **）；
    - ** `denied_roles` 非空 **⇒ ** ** **这些角色一律拒绝 **。
    """

    #: 策略 ID。
    policy_id: str

    #: 允许的角色 —— ** 空 = 不限制 **。
    allowed_roles: tuple[str, ...] = ()

    #: 拒绝的角色 —— ** ** 一票否决 **。
    denied_roles: tuple[str, ...] = ()

    #: ** 「还缺什么」**——** 比如「要绑定某个组」**。
    required_bindings: tuple[str, ...] = ()

    #: 说明 —— ** 给审计看 **。
    description: str = ""

    def evaluate(self, roles: frozenset[str]) -> PolicyEffect:
        """对一组角色求值。

        Args:
            roles: 用户的角色集合

        Returns:
            效果
        """
        #  ** ⚠️ deny 一票否决 **——
        #   ** ** 先看它 **。
        if self.denied_roles and roles.intersection(self.denied_roles):
            return PolicyEffect.DENY

        #  ** ⚠️ 缺绑定 **——
        #   ** ** 「还没绑」**比「没权限」**更早发生 **。
        if self.required_bindings:
            return PolicyEffect.REQUIRE

        #  ** ⚠️ allowed_roles 空 = 不限制 **。
        if self.allowed_roles and not roles.intersection(self.allowed_roles):
            return PolicyEffect.DENY

        return PolicyEffect.ALLOW


@dataclass(frozen=True, slots=True)
class PolicyBinding:
    """一条绑定 —— ** 把「策略」挂到「对象」上 **。

    ⚠️ ** authentik 的 Binding **：
    > 「A Binding links a policy to an application.」

    ⚠️ ** 为什么要单独一个对象 **——
    ** ** 一个应用可以绑多条策略 **，
    ** ** 策略可以绑到很多应用 **——
    ** ** **多对多 **。
    """

    #: 绑定的 ID。
    binding_id: str

    #: 被绑的对象 —— ** 应用 ID **。
    target_id: str

    #: 策略。
    policy: AccessPolicy

    #: 优先级 —— ** ** 小的先算 **。
    priority: int = 0

    #: 启用。
    enabled: bool = True

    def evaluate(self, roles: frozenset[str]) -> PolicyEffect:
        """求值。

        Args:
            roles: 用户的角色集合

        Returns:
            效果
        """
        if not self.enabled:
            return PolicyEffect.ALLOW
        return self.policy.evaluate(roles)


@dataclass(frozen=True, slots=True)
class AccessDecision:
    """一次访问检查的结果。

    ⚠️ ** 为什么要有这个对象 **——
    ** ** 「能不能进」**只是结论 **，
    ** ** ** 「为什么不能」**才是能给人看的 **。
    """

    #: 能不能访问。
    allowed: bool

    #: 效果。
    effect: PolicyEffect = PolicyEffect.ALLOW

    #: 拒绝的理由 —— ** ** 给用户看 **。
    reason: str = ""

    #: 生效的策略 ID —— ** ** 审计用 **。
    policy_id: str = ""

    #: ** 还缺什么 **——** 流程挂起时用 **。
    missing: tuple[str, ...] = ()

    @classmethod
    def allow(cls, *, policy_id: str = "") -> AccessDecision:
        """放行。

        Args:
            policy_id: 生效的策略 ID

        Returns:
            决策
        """
        return cls(allowed=True, effect=PolicyEffect.ALLOW, policy_id=policy_id)

    @classmethod
    def deny(cls, reason: str, *, policy_id: str = "") -> AccessDecision:
        """拒绝。

        Args:
            reason: 理由
            policy_id: 生效的策略 ID

        Returns:
            决策
        """
        return cls(allowed=False, effect=PolicyEffect.DENY, reason=reason, policy_id=policy_id)

    @classmethod
    def require(cls, missing: tuple[str, ...], *, policy_id: str = "") -> AccessDecision:
        """还缺条件。

        Args:
            missing: 缺什么
            policy_id: 生效的策略 ID

        Returns:
            决策
        """
        return cls(
            allowed=False,
            effect=PolicyEffect.REQUIRE,
            reason="还缺必要的绑定",
            policy_id=policy_id,
            missing=missing,
        )


def evaluate_access(
    *,
    roles: frozenset[str],
    bindings: tuple[PolicyBinding, ...],
) -> AccessDecision:
    """求一次访问决策。

    ⚠️ ** ⚠️ 算法 **：
    1. ** ** 按 `priority` 升序 **（** 小的先算 **）；
    2. ** ** 有 `deny` **⇒ ** ** 立刻拒绝 **（** 一票否决 **）；
    3. ** ** 有 `require` **⇒ ** ** 挂起 **；
    4. ** ** 全过 **⇒ ** ** 放行 **。

    ⚠️ ** ⚠️ 没有绑定 **⇒ ** ** 放行 **——
    ** ** ** authentik 的规则 **：
    > 「应用没有绑定 policy 时，用户默认有访问权」。

    Args:
        roles: 用户的角色集合
        bindings: 绑定列表

    Returns:
        决策
    """
    active = tuple(sorted((b for b in bindings if b.enabled), key=lambda b: b.priority))

    if not active:
        return AccessDecision.allow()

    for binding in active:
        effect = binding.evaluate(roles)
        if effect is PolicyEffect.DENY:
            return AccessDecision.deny(
                binding.policy.description or "没有访问权限",
                policy_id=binding.policy.policy_id,
            )
        if effect is PolicyEffect.REQUIRE:
            return AccessDecision.require(
                binding.policy.required_bindings,
                policy_id=binding.policy.policy_id,
            )

    return AccessDecision.allow(policy_id=active[0].policy.policy_id)
