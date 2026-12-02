/* *
 * 根布局—— 整站的 HTML 外壳。
 *
 * 这是 App Router 的唯一入口：
 * Next 把它渲染成 <html> + <body>。
 * app/page.tsx 才是首页。
 *
 * 为什么 metadata 要在这里导出
 *   App Router 的 metadata 约定是「离页面越近越优先」，
 *   根布局的 metadata 是所有页面的兜底。
 */

import { AntDStyleProvider } from '@scholarspace/ui';
import type { Metadata, Viewport } from 'next';

import { AntDHeadStyles } from './antd-style-provider';
import { Providers } from './providers';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: 'ScholarSpace',
    template: '%s · ScholarSpace',
  },
  description: 'ScholarSpace —— 面向科研工作的一体化平台：论文库、演示文稿、编排、社区。',
  applicationName: 'ScholarSpace',
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#f7f7fb' },
    { media: '(prefers-color-scheme: dark)', color: '#12121a' },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      {/*  ** AntD 的样式在服务端就抽出来** ——
           **不然首屏是「裸的」**（ **实测：按钮透明、圆角 0**），
           **等 JS 跑起来才注入 94KB， 首屏会明显跳动**。

           ** 必须包住 body** ——
           **AntD 组件在渲染时把样式注册进 cache**，
           **只有同一个 cache， `extractStyle` 才抽得到**。 */}
      <body>
        {/*  ** AntD 的样式在服务端就抽出来** ——
             **不然首屏是「裸的」**（ **实测：按钮透明、圆角 0**），
             **等 JS 跑起来才注入 94KB， 首屏会明显跳动**。

             ** 顺序很重要** ——
             **① `AntDStyleProvider` 在外** ——  **它建 cache**；
             **② `AntDHeadStyles` 在内** ——  **它从 Context 拿同一个 cache 抽取**。
             **顺序反了， 抽出来就是空的**。 */}
        <AntDStyleProvider>
          <AntDHeadStyles>
            <Providers>{children}</Providers>
          </AntDHeadStyles>
        </AntDStyleProvider>
      </body>
    </html>
  );
}
