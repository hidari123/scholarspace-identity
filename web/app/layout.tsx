/**
 * 根布局 —— 登录站的 HTML 外壳。
 *
 * ⚠️ **这是 App Router 的唯一入口** ——
 *   Next 把它渲染成 <html> + <body>。
 *
 * ⚠️ **为什么 metadata 在这里导出** ——
 *   App Router 的约定是「离页面越近越优先」，
 *   根布局的 metadata 是所有页面的兜底。
 */

import type { Metadata, Viewport } from 'next';

import { Providers } from './providers';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: '登录 · ScholarSpace',
    template: '%s · ScholarSpace',
  },
  description:
    '登录 ScholarSpace —— 一个账号通行论文库、演示文稿、编排与社区。',
  applicationName: 'ScholarSpace',
  robots: {
    // ⚠️ **登录页不该被搜索引擎收录** ——
    //   收录了会浪费抓取预算，还可能泄露 OAuth 回调地址。
    index: false,
    follow: false,
  },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#f7f7fb' },
    { media: '(prefers-color-scheme: dark)', color: '#12121a' },
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
