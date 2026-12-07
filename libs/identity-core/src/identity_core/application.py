"""应用模型 —— ** 「Provider 的另一半」**。

⚠️ 为什么要有这一层（authentik 的模型）：
   > 「Application 是用户通过 authentik 访问的软件。
   > **它的 bindings 控制谁能访问它**，
   > **它的设置控制它在「应用面板」上长什么样**。」

⚠️ 我们原来的 `ClientRegistration` 只是 **Provider** ——
   它知道「怎么连」（client_id / secret / redirect_uris），
   但**不知道「长什么样」**（名字 / 图标 / 启动 URL）。

⚠️ ⇒ 门户要渲染卡片，就缺这一半。
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["Application", "ApplicationIcon"]


@dataclass(frozen=True, slots=True)
class ApplicationIcon:
    """应用图标。

    ⚠️ 三种来源都要支持 —— 各站的图标形式不一样。
    """

    #: 图标的类型。
    kind: str = "emoji"
    #: 图标的值（emoji 字符 / URL / 名称）。
    value: str = ""

    #: 图标类型 —— emoji 字符。
    EMOJI = "emoji"
    #: 图标类型 —— 图片地址。
    URL = "url"
    #: 图标类型 —— 组件名（前端自己找组件）。
    NAME = "name"


@dataclass(frozen=True, slots=True)
class Application:
    """一个「应用」—— 门户上的一张卡片。

    ⚠️ 这是**公开信息**，不含任何密钥 ——
       前端可以直接拿。
    """

    #: 应用 id —— 跟 Provider 的 `client_id` 对应。
    app_id: str

    #: 卡片上显示的名字。
    name: str

    #: 点开去哪里（绝对 URL）。
    #:
    #: ⚠️ 留空的话，门户上**不显示**这张卡片 ——
    #:    authentik 的规则：「应用面板上显示一个应用的条件：
    #:    **用户有访问权 + 应用有受支持的启动 URL + 「从应用面板隐藏」是关的**」。
    launch_url: str = ""

    #: 一句话介绍 —— 显示在卡片的 ⋮ 菜单里。
    description: str = ""

    #: 发布方 —— 显示在卡片的 ⋮ 菜单里。
    publisher: str = "ScholarSpace"

    #: 图标。
    icon: ApplicationIcon = field(default_factory=ApplicationIcon)

    #: 谁能访问 ——
    #:   **空 = 所有登录用户都能访问**（authentik 的默认行为）；
    #:   非空 = 只有这些角色能访问。
    allowed_roles: tuple[str, ...] = ()

    #: 从门户上隐藏（** 但还能通过 URL 直接访问 **）。
    #:
    #: ⚠️ authentik 的原话：
    #:    「关于在不改变谁能访问的情况下隐藏应用，见 Hide applications」。
    hidden_from_portal: bool = False

    #: 排序权重 —— 小的排前面。
    order: int = 0

    def is_visible_to(self, roles: frozenset[str]) -> bool:
        """这个应用对某个用户可不可见。

        ⚠️ authentik 的规则：
           「应用没有绑定 policy 时，用户默认有访问权」。

        Args:
            roles: 用户的角色集合

        Returns:
            可见返回 `True`
        """
        # 被隐藏的 —— 门户上不显示。
        if self.hidden_from_portal:
            return False

        # 没有启动 URL —— 没地方可跳。
        if not self.launch_url:
            return False

        # 没限制角色 —— 所有登录用户都能用。
        if not self.allowed_roles:
            return True

        return bool(roles & frozenset(self.allowed_roles))

    def to_dict(self) -> dict[str, object]:
        """转成可 JSON 序列化的字典 —— 前端直接用。

        ⚠️ 不含任何密钥。

        Returns:
            字典
        """
        return {
            "app_id": self.app_id,
            "name": self.name,
            "launch_url": self.launch_url,
            "description": self.description,
            "publisher": self.publisher,
            "icon": {"kind": self.icon.kind, "value": self.icon.value},
            "allowed_roles": list(self.allowed_roles),
            "hidden_from_portal": self.hidden_from_portal,
            "order": self.order,
        }
