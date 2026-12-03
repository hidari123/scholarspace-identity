'use client';

/**
 * 授权错误页的交互部分。
 *
 * ======================================================================
 * 为什么拆成「服务端页面 + client 屏幕组件」
 * ======================================================================
 *
 * ** 路由文件（`app/<route>/page.tsx`）是服务端组件 **，
 *   ** 只负责「挂上去」**；** 交互全在本文件（client 组件）里 **。
 *
 * ** 这样做的好处 **——
 * - ** 路由层是服务端组件 **，** 静态预渲染直接产出完整 HTML **；
 * - ** 交互层是 client 组件 **，** 浏览器里才跑 **；
 * - ** 两层可以各自单独测试 **。
 */

import { AuthPanel } from '@scholarspace/identity-ui';
import { Alert, AuthFooter, AuthPage, SiteBrand, useTranslate } from '@scholarspace/ui';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useEffect } from 'react';

/**
 * 授权错误页 —— OAuth 回调失败时的落地页。
 *
 * @returns the auth-error page markup
 */
export function AuthErrorScreen() {
  return (
    <Suspense fallback={null}>
      <AuthErrorScreenContent />
    </Suspense>
  );
}

/**
 * AuthErrorScreen 的内容部分 —— ** 用了 `useSearchParams` **。
 *
 * ⚠️ ** 必须在 `<Suspense>` 里 **——
 *   ** `useSearchParams` 会让整条路由退化成 CSR bailout **，
 *   ** 静态预渲染时 Next 会直接报错 **：
 * ```
 * useSearchParams() should be wrapped in a suspense boundary
 * ```
 *
 * @returns the content markup
 */
function AuthErrorScreenContent() {
  const t = useTranslate();
  const router = useRouter();
  const searchParams = useSearchParams();

  const errorCode = searchParams.get('error') ?? '';

  //  ** 记日志 **——  ** 具体的错误码只给开发看 **。
  useEffect(() => {
    if (errorCode) {
      // biome-ignore lint/suspicious/noConsole: OAuth 失败要留痕，错误码只给开发看
      console.error('[identity] oauth error:', errorCode);
    }
  }, [errorCode]);

  return (
    <AuthPage brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <AuthPanel
        title={t('identity.title.authError')}
        description={t('identity.subtitle.authError')}
      >
        <Alert type="error" showIcon title={t('identity.error.authFailed')} className="mb-4" />
        <button
          type="button"
          className="cursor-pointer border-none bg-none p-0 text-[12.5px] text-[var(--color-text-link)]"
          onClick={() => router.push('/')}
        >
          {t('identity.action.backToSignIn')}
        </button>
      </AuthPanel>
    </AuthPage>
  );
}
