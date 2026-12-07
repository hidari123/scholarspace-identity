"""本地假 SMTP —— ** 开发用 **。

=====================================================================
⚠️ 为什么需要这个
=====================================================================

** 「注册 → 收信 → 验证」**这条链路**必须真的跑一遍 **，
** ** ** ** 但**不需要真的发出去 **。

** ⇒ ** 起一个本地 SMTP **——
** ** ** ** 邮件**落到终端 **，
** ** ** ** ** 但**发信、认证、传输**全是真的 **。

** ⚠️ ** 和「console 模式」**的区别 **：
- ** console **——** ** 连 SMTP **都没连 **；
- ** ** 这个 **——** ** ** 真的走 SMTP 协议 **。

** ⇒ ** ** 所以**它能验证「SMTP 配置对不对」**。

=====================================================================
⚠️ 为什么自己写
=====================================================================

** `smtpd` **在 Python 3.12 **被删了 **——
** ** ** ** ** 不想为一个开发工具**加依赖 **。

** ⇒ ** SMTP 协议**就那几个动词 **——
** ** ** ** `EHLO` / `MAIL FROM` / `RCPT TO` / `DATA` / `QUIT` **。

=====================================================================
用法
=====================================================================

```bash
python scripts/fake_smtp.py --port 1025
```

** ⇒ ** 然后配 **：
```
SMTP_HOST=127.0.0.1
SMTP_PORT=1025
SMTP_SECURE=false
SMTP_USERNAME=demo
SMTP_PASSWORD=demo
```
"""

from __future__ import annotations

import argparse
import asyncio
import email
import sys
from typing import Any

#: 欢迎语。
BANNER = "220 scholarspace-fake-smtp ready"


def _decode_body(raw: str) -> str:
    """把邮件正文**解码**成能看的文本。

    ⚠️ ** ⚠️ ⚠️ 为什么必须解码 **——
    ** ** ** ** 中文标题和正文**会被编成 quoted-printable **，
    ** ** ** ** ** 不解码的话**是一堆 `=E4=BD=A0` **，
    ** ** ** ** ** ** ** ** ** 验证链接**根本认不出来 **。

    ⚠️ ** 顺带把 base64 也解了 **——
    ** ** ** ** 有些邮件用 base64 **。

    Args:
        raw: 原始邮件

    Returns:
        能看的文本
    """
    try:
        message = email.message_from_string(raw)
        if not message.is_multipart():
            payload = message.get_payload(decode=True)
            if payload is None:
                return raw
            charset = message.get_content_charset() or "utf-8"
            return payload.decode(charset, "replace")

        parts: list[str] = []
        for part in message.walk():
            if part.get_content_maintype() == "multipart":
                continue
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            charset = part.get_content_charset() or "utf-8"
            parts.append(payload.decode(charset, "replace"))
        return "\n".join(parts)
    except Exception:  # noqa: BLE001
        #  ** ⚠️ 解不了**就**原样返回 **——** ** ** 总比没有强 **。
        return raw


class FakeSMTPProtocol(asyncio.Protocol):
    """一个说 SMTP 的连接。

    ⚠️ ** 只支持**发信**要用的动词 **——
    ** ** ** ** ** 别的**直接说「我不支持」**。
    """

    def __init__(self, on_message: Any) -> None:
        """建一个连接。

        Args:
            on_message: 收到完整邮件时调的回调
        """
        self._on_message = on_message
        self._buffer = ""
        self._in_data = False
        self._data_lines: list[str] = []
        self._mail_from = ""
        self._rcpt_to: list[str] = []

    def connection_made(self, transport: Any) -> None:
        """连接建立。

        Args:
            transport: 传输层
        """
        self._transport = transport
        transport.write(f"{BANNER}\r\n".encode())

    def data_received(self, data: bytes) -> None:
        """收到数据。

        Args:
            data: 数据
        """
        self._buffer += data.decode("utf-8", "replace")

        while "\r\n" in self._buffer:
            line, _, self._buffer = self._buffer.partition("\r\n")

            if self._in_data:
                if line == ".":
                    self._in_data = False
                    self._finish_data()
                    self._transport.write(b"250 OK\r\n")
                else:
                    self._data_lines.append(line)
                continue

            self._handle_command(line)

    def _handle_command(self, line: str) -> None:
        """处理一行命令。

        Args:
            line: 命令
        """
        upper = line.upper()

        if upper.startswith("EHLO") or upper.startswith("HELO"):
            self._transport.write(b"250-scholarspace-fake-smtp\r\n250 AUTH PLAIN LOGIN\r\n")
        elif upper.startswith("AUTH"):
            #  ** ⚠️ 什么都能过 **——
            #   ** ** ** 它是**开发工具** **，** 不是**真的 SMTP **。
            self._transport.write(b"235 Authentication successful\r\n")
        elif upper.startswith("MAIL FROM"):
            self._mail_from = line.split(":", 1)[-1].strip().strip("<>")
            self._transport.write(b"250 OK\r\n")
        elif upper.startswith("RCPT TO"):
            self._rcpt_to.append(line.split(":", 1)[-1].strip().strip("<>"))
            self._transport.write(b"250 OK\r\n")
        elif upper == "DATA":
            self._in_data = True
            self._data_lines = []
            self._transport.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
        elif upper == "RSET":
            self._mail_from = ""
            self._rcpt_to = []
            self._transport.write(b"250 OK\r\n")
        elif upper == "NOOP":
            self._transport.write(b"250 OK\r\n")
        elif upper == "QUIT":
            self._transport.write(b"221 Bye\r\n")
            self._transport.close()
        else:
            self._transport.write(b"502 Command not implemented\r\n")

    def _finish_data(self) -> None:
        """一封邮件收完了。

        ⚠️ ** ⚠️ 正文要**解码** **——
        ** ** ** ** 中文标题**和正文**会被编成 quoted-printable **，
        ** ** ** ** ** 不解码的话**根本没法看 **。

        ⚠️ ** 打印到终端 **——
        ** ** ** ** 开发时**直接从这儿复制验证链接 **。
        """
        raw = "\n".join(self._data_lines)
        content = _decode_body(raw)

        print(  # noqa: T201 -- 开发工具，必须看得见
            "\n"
            "══════════════════════════════════════════\n"
            "【假 SMTP 收到一封信】\n"
            f"发件人：{self._mail_from}\n"
            f"收件人：{', '.join(self._rcpt_to)}\n"
            "──────────────────────────────────────────\n"
            f"{content}\n"
            "══════════════════════════════════════════\n",
            flush=True,
        )
        self._on_message(self._mail_from, tuple(self._rcpt_to), content)
        self._mail_from = ""
        self._rcpt_to = []


async def _serve(host: str, port: int) -> None:
    """跑服务器。

    Args:
        host: 监听地址
        port: 监听端口
    """
    loop = asyncio.get_running_loop()
    messages: list[tuple[str, tuple[str, ...], str]] = []

    def on_message(
        mailfrom: str,
        rcpttos: tuple[str, ...],
        content: str,
    ) -> None:
        """收到一封邮件。

        Args:
            mailfrom: 发件人
            rcpttos: 收件人
            content: 内容
        """
        messages.append((mailfrom, rcpttos, content))

    server = await loop.create_server(
        lambda: FakeSMTPProtocol(on_message),
        host,
        port,
    )

    print(f"假 SMTP 跑在 {host}:{port}", flush=True)
    print("配这些环境变量：", flush=True)
    print(f"  SMTP_HOST={host}", flush=True)
    print(f"  SMTP_PORT={port}", flush=True)
    print("  SMTP_SECURE=false", flush=True)
    print("  SMTP_USERNAME=demo", flush=True)
    print("  SMTP_PASSWORD=demo", flush=True)
    print("\nCtrl+C 停。\n", flush=True)

    async with server:
        await server.serve_forever()


def main(argv: list[str] | None = None) -> int:
    """跑这个服务器。

    Args:
        argv: 命令行参数

    Returns:
        退出码
    """
    parser = argparse.ArgumentParser(description="本地假 SMTP（开发用）")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=1025, help="监听端口")
    args = parser.parse_args(argv)

    try:
        asyncio.run(_serve(args.host, args.port))
    except KeyboardInterrupt:
        print("\n停了。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
