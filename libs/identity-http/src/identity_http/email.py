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
from dataclasses import dataclass
from email.message import EmailMessage as StdEmailMessage

__all__ = [
    "ConsoleEmailSender",
    "SmtpConfig",
    "SmtpEmailSender",
    "build_email_sender",
]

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


#: SMTP 的 SSL 端口。
SMTP_SSL_PORT = 465

#: SMTP 的 STARTTLS 端口。
SMTP_STARTTLS_PORT = 587


@dataclass(frozen=True, slots=True)
class SmtpConfig:
    """SMTP 的连接参数 —— ** 打包成一个对象 **。

    ⚠️ ** 为什么打包 **——
    ** ** ** ** 参数超过 5 个 ruff 会报 `PLR0913` **，
    ** ** ** ** 而且「一堆散参数」根本记不住谁是谁 **。
    """

    #: SMTP 服务器。
    host: str

    #: 端口。
    port: int = SMTP_STARTTLS_PORT

    #: 用户名。
    username: str = ""

    #: 密码。
    password: str = ""

    #: 发件人地址 —— ** 空就是用 username **。
    from_address: str = ""

    #: 是不是用 SSL（** 465 **）。
    secure: bool = False

    #: 是不是用 STARTTLS（** 587 **）。
    starttls: bool = True


class SmtpEmailSender:
    """真发邮件 —— ** 生产用 **。

    ⚠️ ** 静默失败 **——
    ** 发不出去不能抛异常打断注册 **，
    ** 但要 warn **（** 不然没人知道信没发出去 **）。

    ⚠️ ** ⚠️ ⚠️ 三种连接方式 **——
    ** ** ** ** `secure=True` **⇒ ** ** ** 用 `SMTP_SSL` **（** 465 **）；
    ** ** ** ** `starttls=True` **⇒ ** ** ** 用 `SMTP` + `STARTTLS` **（** 587 **）；
    ** ** ** * 两个都 False **⇒ ** ** ** 明文 **（** 只给**本地假 SMTP **用 **）。

    ** ⇒ ** 163 / 126 邮箱**必须用 SSL **——
    ** ** ** ** ** 它们的 587 端口**不给 STARTTLS **。
    """

    __slots__ = ("_config",)

    def __init__(self, config: SmtpConfig) -> None:
        """建 SMTP 发送器。

        Args:
            config: 连接参数
        """
        self._config = config

    async def send(self, to: str, subject: str, body: str) -> bool:
        """发一封邮件。

        Args:
            to: 收件人
            subject: 标题
            body: 正文

        Returns:
            发成功返回 `True`
        """
        config = self._config
        try:
            std_message = StdEmailMessage()
            std_message["Subject"] = subject
            std_message["From"] = config.from_address or config.username
            std_message["To"] = to
            std_message.set_content(body)

            if config.secure:
                #  ** 465 **——** ** 直连 SSL **。
                with smtplib.SMTP_SSL(
                    config.host,
                    config.port,
                    timeout=30,
                ) as server:
                    server.login(config.username, config.password)
                    server.send_message(std_message)
            elif config.starttls:
                #  ** 587 **——** ** 先明文握手，再升级 **。
                with smtplib.SMTP(config.host, config.port, timeout=30) as server:
                    server.starttls()
                    if config.username:
                        server.login(config.username, config.password)
                    server.send_message(std_message)
            else:
                #  ** ⚠️ 明文 **——
                #   ** ** ** ** 只给**本地开发**的假 SMTP 用 **。
                with smtplib.SMTP(config.host, config.port, timeout=30) as server:
                    if config.username:
                        server.login(config.username, config.password)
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

    ⚠️ ** ⚠️ 环境变量 **——
    ```
    SMTP_HOST      smtp.163.com
    SMTP_PORT      465
    SMTP_SECURE    true          # ⚠️ 465 用 SSL，587 用 STARTTLS
    SMTP_STARTTLS  false         # ⚠️ 587 用 STARTTLS（⚠️ 默认 true）
    SMTP_USERNAME  hidari1234@163.com
    SMTP_PASSWORD  你的客户端授权码
    SMTP_FROM      hidari1234@163.com
    ```

    ⚠️ ** ⚠️ 本地假 SMTP **——
    ** ** ** ** 它**不支持 STARTTLS **，
    ** ** ** ** ** 所以要配 **`SMTP_STARTTLS=false` **。

    Returns:
        邮件发送器
    """
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        return ConsoleEmailSender()

    try:
        port = int(os.environ.get("SMTP_PORT", str(SMTP_STARTTLS_PORT)))
    except ValueError:
        port = SMTP_STARTTLS_PORT

    #  ** ⚠️ secure **的默认值**跟着端口走 **——
    #   ** ** ** 465 **是 SSL 端口 **，
    #   ** ** ** ** 忘了配 `SMTP_SECURE` **也能连上 **。
    secure_raw = os.environ.get("SMTP_SECURE", "").strip().lower()
    secure = (
        secure_raw in ("1", "true", "yes", "on") if secure_raw else port == SMTP_SSL_PORT
    )

    #  ** ⚠️ starttls **的默认值**也跟端口走 **——
    #   ** ** ** 465 **是 SSL **，** ** ** ** ** 不该再 STARTTLS **；
    #   ** ** ** ** 587 **默认用 STARTTLS **。
    starttls_raw = os.environ.get("SMTP_STARTTLS", "").strip().lower()
    starttls = (
        starttls_raw in ("1", "true", "yes", "on") if starttls_raw else not secure
    )

    return SmtpEmailSender(
        SmtpConfig(
            host=host,
            port=port,
            username=os.environ.get("SMTP_USERNAME", ""),
            password=os.environ.get("SMTP_PASSWORD", ""),
            from_address=os.environ.get(
                "SMTP_FROM",
                os.environ.get("SMTP_USERNAME", ""),
            ),
            secure=secure,
            starttls=starttls,
        ),
    )
