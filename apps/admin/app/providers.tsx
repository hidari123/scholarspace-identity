'use client';

/* *
 * 客户端 Provider 层。
 *
 * ⚠️ ** 跟 identity 的 `apps/web` **完全一样 **——
 * ** ** ** ** 「每个页面的整体ui是相同的」**要求 **，
 * ** ** * * ** ** Provider 树**也得一样 **。
 */

import { type BrandConfig, ScholarSpaceProvider } from '@scholarspace/ui';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

import { usePreferences } from '../src/core/preferences';

export interface ProvidersProps {
  /** 品牌配置。*/
  brand?: BrandConfig | undefined;
  /** 界面语言。*/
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
  const preferences = usePreferences();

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
      <ScholarSpaceProvider
        {...(brand ? { brand } : {})}
        preferences={{
          scheme: preferences.scheme,
          mode: preferences.colorMode,
          density: preferences.density,
          locale: preferences.locale,
        }}
        locale={locale ?? preferences.locale ?? 'zh-CN'}
      >
        {children}
      </ScholarSpaceProvider>
    </QueryClientProvider>
  );
}
