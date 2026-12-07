"""应用注册表 —— ** 门户上有哪些卡片 **。

=====================================================================
⚠️ 为什么从环境变量读
=====================================================================

** 各站的地址是**部署相关**的** ——
** ** 开发是 `127.0.0.1:3113`，生产是 `paper.scholarspace.com`**。

** ⇒ 写死在代码里不行**。
** ⇒ 从环境变量读，** 每个部署自己配 **。

** ⚠️ 但「有哪些站」是**产品结构**，** 不是部署配置 **——
** ** 所以名字 / 图标 / 描述写死在代码里 **，
** ** 只有 `launch_url` 从环境变量覆盖 **。
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from identity_core.application import Application, ApplicationIcon

__all__ = ["DEFAULT_APPLICATIONS", "ApplicationRegistry", "build_applications"]


#: 5 个站的标准应用定义 —— ** ⚠️ 只有 launch_url 是部署相关的 **。
DEFAULT_APPLICATIONS: tuple[Application, ...] = (
    Application(
        app_id="identity",
        name="统一登录",
        launch_url="",  #  ** 从环境变量填 **。
        description="所有站共用的身份中心",
        icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="🔐"),
        order=0,
    ),
    Application(
        app_id="paper",
        name="论文库",
        launch_url="",  #  ** 从环境变量填 **。
        description="上传 PDF、AI 解析、文献管理、语义检索",
        icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="📄"),
        order=1,
    ),
    Application(
        app_id="slides",
        name="演示文稿",
        launch_url="",
        description="从论文生成汇报 PPT，含讲稿和备注",
        icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="📊"),
        order=2,
    ),
    Application(
        app_id="orchestra",
        name="编排",
        launch_url="",
        description="把论文、PPT、检索串成一条可复现的流水线",
        icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="🔀"),
        order=3,
    ),
    Application(
        app_id="community",
        name="社区",
        launch_url="",
        description="同行讨论、论文分享、学术币激励",
        icon=ApplicationIcon(kind=ApplicationIcon.EMOJI, value="💬"),
        order=4,
    ),
)


@dataclass
class ApplicationRegistry:
    """应用注册表。"""

    #: app_id → 应用。
    applications: dict[str, Application]

    def get(self, app_id: str) -> Application | None:
        """按 ID 取应用。

        Args:
            app_id: 应用 ID

        Returns:
            应用；不存在返回 `None`
        """
        return self.applications.get(app_id)

    def all(self) -> tuple[Application, ...]:
        """所有应用（** 按 order 排序 **）。

        Returns:
            应用列表
        """
        return tuple(sorted(self.applications.values(), key=lambda app: app.order))

    def visible_to(self, roles: frozenset[str]) -> tuple[Application, ...]:
        """某个用户能看到哪些应用。

        ** ⚠️ 这就是门户要渲染的列表 **。

        Args:
            roles: 用户的角色集合

        Returns:
            可见的应用（** 按 order 排序 **）
        """
        return tuple(app for app in self.all() if app.is_visible_to(roles))


def build_applications() -> ApplicationRegistry:
    """组装应用注册表。

    ** ⚠️ `launch_url` 从环境变量覆盖 **——
    ** ** `SCHOLARSPACE_APP_<ID>_URL` **。

    ** 没配的话 `launch_url` 是空的** ——
    ** ** 门户上就不显示这张卡片 **（** authentik 的规则 **）。

    Returns:
        应用注册表
    """
    applications: dict[str, Application] = {}

    for template in DEFAULT_APPLICATIONS:
        env_key = f"SCHOLARSPACE_APP_{template.app_id.upper()}_URL"
        launch_url = os.environ.get(env_key, template.launch_url).strip()

        #  ** ⚠️ 没配 URL 就跳过 **——
        #   ** ** 门户上显示一张点不开的卡片没意义 **。
        if not launch_url:
            continue

        applications[template.app_id] = Application(
            app_id=template.app_id,
            name=template.name,
            launch_url=launch_url,
            description=template.description,
            publisher=template.publisher,
            icon=template.icon,
            allowed_roles=template.allowed_roles,
            hidden_from_portal=template.hidden_from_portal,
            order=template.order,
        )

    return ApplicationRegistry(applications=applications)
