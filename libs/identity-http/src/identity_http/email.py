"""发邮件的实现 —— ** console（开发）/ SMTP（生产）**。

⚠️ 为什么开发用 console：
   ** 开发环境不该真的发邮件 **——
   ** 会打扰真人、会被限流、也测不了「邮件内容对不对」**。

   ⇒ console 实现把邮件打到终端 ——
   ** 开发时直接从终端复制验证链接 **，
   ** 不用配 SMTP 也能把注册流程走通 **。
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage as StdEmailMessage

__all__ = ["ConsoleEmailSender", "SmtpEmailSender", "build_email_sender"]

#: 日志器。
logger = logging.getLogger(__name__)


class ConsoleEmailSender:
    """把邮件打到终端 —— ** 开发用 **。

    ⚠️ ** 为什么用 `print` 而不是 `logger`** ——
    ** uvicorn 只配置它自己的 logger **，
    ** 我们的 `logger.info` 会被默认级别（WARNING）吃掉 **，
    ** 实测：注册成功了，但终端里看不到验证链接 **。

    ⇒ 开发工具必须「一定看得见」——** 用 `print`**。

    ⚠️ ** 邮件内容含 token**，
    ** 所以这个类绝不能在生产用 **。
    """

    async def send(self, to: str, subject: str, body: str) -> bool:
        """把邮件打到终端。

        Args:
            to: 收件人
            subject: 标题
            body: 正文

        Returns:
            永远返回 `True`
        """
        #  ⚠️ 用 print 而不是 logger —— 见类文档。
        print(  # noqa: T201 —— 开发工具，必须看得见
            "\n"
            "══════════════════════════════════════════\n"
            "【开发邮件】—— 没配 SMTP_HOST，所以没真发\n"
            f"收件人：{to}\n"
            f"标题：  {subject}\n"
            "──────────────────────────────────────────\n"
            f"{body}\n"
            "══════════════════════════════════════════\n",
            flush=True,
        )
        return True


class SmtpEmailSender:
    """真发邮件 —— ** 生产用 **。

    ⚠️ ** 静默失败 **——
    ** 发不出去不能抛异常打断注册 **，
    ** 但要 warn **（** 不然没人知道信没发出去 **）。
    """

    __slots__ = ("_from_address", "_host", "_password", "_port", "_username")

    def __init__(
        self,
        host: str,
        port: int = 587,
        username: str = "",
        password: str = "",
        from_address: str = "",
    ) -> None:
        """建 SMTP 发送器。

        Args:
            host: SMTP 服务器
            port: 端口
            username: 用户名
            password: 密码
            from_address: 发件人地址
        """
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_address = from_address or username

    async def send(self, to: str, subject: str, body: str) -> bool:
        """发一封邮件。

        Args:
            to: 收件人
            subject: 标题
            body: 正文

        Returns:
            发成功返回 `True`
        """
        try:
            std_message = StdEmailMessage()
            std_message["Subject"] = subject
            std_message["From"] = self._from_address
            std_message["To"] = to
            std_message.set_content(body)

            with smtplib.SMTP(self._host, self._port, timeout=30) as server:
                server.starttls()
                if self._username:
                    server.login(self._username, self._password)
                server.send_message(std_message)
        except Exception as exc:  # noqa: BLE001
            #  ⚠️ 静默失败最可怕 —— 至少要 warn。
            logger.warning("发邮件失败（收件人=%s）：%s", to, exc)
            return False
        else:
            return True


def build_email_sender() -> ConsoleEmailSender | SmtpEmailSender:
    """组装邮件发送器。

    ⚠️ ** 没配 `SMTP_HOST` 就用 console **——
    ** ** 这样开发环境零配置就能把注册流程走通 **。

    Returns:
        邮件发送器
    """
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        return ConsoleEmailSender()

    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError:
        port = 587

    return SmtpEmailSender(
        host=host,
        port=port,
        username=os.environ.get("SMTP_USERNAME", ""),
        password=os.environ.get("SMTP_PASSWORD", ""),
        from_address=os.environ.get("SMTP_FROM", os.environ.get("SMTP_USERNAME", "")),
    )
