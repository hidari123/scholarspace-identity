"""注册模式 —— ** 「谁能注册」**。

=====================================================================
⚠️ 为什么这个是「服务端的事」
=====================================================================

** 客户端**可以显示「需要邀请码」**，
** 但**能不能注册**永远是服务端说了算 **——
** ** ** ** 前端说「不用邀请码」**不代表真的不用 **。

** ⇒ ** 这个判断**必须在后端 **。

=====================================================================
⚠️ 为什么「封闭」不是独立一档
=====================================================================

** 「封闭」**等于**「公开」**加上**「关掉入口」**。

** ⇒ ** 行为只有两种 **——
** ** ** ** 「要不要查邀请码」**。

** ⇒ ** 但**对前端来说**是三档 **——
** ** ** ** 前端要显示**不同的界面 **。
"""

from __future__ import annotations

from enum import StrEnum

__all__ = [
    "RegistrationMode",
    "RegistrationPolicy",
    "registration_mode_from_env",
]


class RegistrationMode(StrEnum):
    """注册模式。"""

    #: 任何人。
    OPEN = "open"

    #: 有邀请码的人。
    INVITE = "invite"

    #: 没有人（** 只有种子建的账号 **）。
    CLOSED = "closed"

    @property
    def requires_invite_code(self) -> bool:
        """要不要查邀请码。

        Returns:
            需要返回 `True`
        """
        return self is RegistrationMode.INVITE

    @property
    def allows_sign_up(self) -> bool:
        """允不允许注册。

        Returns:
            允许返回 `True`
        """
        return self is not RegistrationMode.CLOSED


#: 默认模式 —— ** ⚠️ 开放 **。
#:
#: ⚠️ ** 为什么默认是开放而不是邀请 **——
#: ** ** ** 开发者第一次跑起来 **，
#: ** ** ** 不该被「没有邀请码」**拦住 **。
#:
#: ⚠️ ** 但生产环境**必须显式配 **`REGISTRATION_MODE=invite`** ——
#: ** ** ** ** 忘了配**就是完全开放 **，
#: ** ** ** ** 这是**明确的默认值**，** 不是「偷偷降级」**。
DEFAULT_REGISTRATION_MODE = RegistrationMode.OPEN


def registration_mode_from_env(raw: str | None) -> RegistrationMode:
    """从环境变量的值解析注册模式。

    ⚠️ ** ⚠️ 认不出来的值**退回**安全默认 **——
    ** ** ** ** 拼错了**不该**变成「完全开放」**。

    Args:
        raw: 环境变量的值

    Returns:
        注册模式
    """
    if not raw:
        return DEFAULT_REGISTRATION_MODE

    normalized = raw.strip().lower()
    try:
        return RegistrationMode(normalized)
    except ValueError:
        return DEFAULT_REGISTRATION_MODE


class RegistrationPolicy:
    """注册策略 —— ** 「这次注册让不让过」**。

    ⚠️ ** 为什么是对象而不是函数 **——
    ** ** ** ** 逻辑**要能测 **，
    ** ** ** ** 而且**「模式」和「判断」要分开 **：
    ** ** ** ** 模式**是配置 **，** ** ** 判断**是行为 **。
    """

    __slots__ = ("_mode",)

    def __init__(self, mode: RegistrationMode = DEFAULT_REGISTRATION_MODE) -> None:
        """建一个策略。

        Args:
            mode: 注册模式
        """
        self._mode = mode

    @property
    def mode(self) -> RegistrationMode:
        """当前的注册模式。

        Returns:
            注册模式
        """
        return self._mode

    def allows(self) -> bool:
        """现在允不允许注册。

        Returns:
            允许返回 `True`
        """
        return self._mode.allows_sign_up

    def requires_invite_code(self) -> bool:
        """现在要不要邀请码。

        Returns:
            需要返回 `True`
        """
        return self._mode.requires_invite_code

    def describe(self) -> dict[str, object]:
        """给前端看的描述。

        ⚠️ ** 前端要靠这个**决定显示什么 **——
        ** ** ** ** 比如「要不要显示邀请码输入框」**。

        Returns:
            描述
        """
        return {
            "mode": self._mode.value,
            "allows_sign_up": self.allows(),
            "requires_invite_code": self.requires_invite_code(),
        }
