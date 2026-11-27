'use client';

/**
 * 客户端 Provider 层。
 *
 * ⚠️ **为什么单独一个文件** ——
 *   根布局是服务端组件，它不能直接用带 hook 的 Provider。
 *   把 Provider 集中到一个带 'use client' 的文件里，
 *   服务端布局只 import 这一个文件，
 *   这样整个 Provider 树就是一个 client boundary，
 *   页面内容（服务端组件）依然在 boundary 之外。
 *
 * ⚠️ **这是 App Router 的核心模式** ——
 *   服务端布局 -> client providers -> 服务端页面。
 */

import { type BrandConfig, ScholarSpaceProvider } from '@scholarspace/ui';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

import { IDENTITY_MESSAGES } from '@scholarspace/identity-ui';

import { AntdStyleProvider } from '../src/providers/AntdStyleProvider';

export interface ProvidersProps {
  /** 品牌配置（服务端算好传进来）。 */
  brand?: BrandConfig | undefined;
  /** 界面语言（服务端从 cookie/header 读出来）。 */
  locale?: string | undefined;
  children: React.ReactNode;
}

/**
 * 客户端 Provider 树。
 *
 * @param props the component props
 * @returns the provider tree
 */
export function Providers({ brand, locale, children }: ProvidersProps) {
  // ⚠️ **QueryClient 必须在 client 里用 useState 创建** ——
  //   模块级的单例在服务端会被多个请求共享，缓存会串。
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60_000,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      {/* AntD 的样式要在服务端就提取出来，否则首屏是「没样式的原始 HTML」。 */}
      <AntdStyleProvider>
        <ScholarSpaceProvider
          {...(brand ? { brand } : {})}
          locale={locale ?? 'zh-CN'}
          // 主站文案通过 namespaces 合并，
          // 这样 common.* 那些公共文案不会丢。
          namespaces={{ identity: IDENTITY_MESSAGES }}
        >
          {children}
        </ScholarSpaceProvider>
      </AntdStyleProvider>
    </QueryClientProvider>
  );
}
