/* *
 * 根布局 —— ** 整个站的 HTML 外壳 **。
 *
 * ⚠️ ** 跟 identity 的 `apps/web` **完全一样 **——
 * ** ** ** ** 「每个页面的整体ui是相同的」**。
 */

import { AntDStyleProvider } from '@scholarspace/ui';
import type { Metadata, Viewport } from 'next';

import { AntDHeadStyles } from './antd-style-provider';
import { Providers } from './providers';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: 'ScholarSpace 管理面板',
    template: '%s · ScholarSpace 管理面板',
  },
  description: 'ScholarSpace 管理面板 —— 四种权限各归其位。',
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
      <body>
        <AntDStyleProvider>
          <AntDHeadStyles>
            <Providers>{children}</Providers>
          </AntDHeadStyles>
        </AntDStyleProvider>
      </body>
    </html>
  );
}
