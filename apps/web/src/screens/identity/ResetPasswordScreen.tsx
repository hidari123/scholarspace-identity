'use client';

/**
 * 重置密码页的交互部分。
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

import { AuthPanel, ResetPasswordForm } from '@scholarspace/identity-ui';
import { AuthFooter, AuthPage, SiteBrand, useTranslate } from '@scholarspace/ui';
import { useSearchParams } from 'next/navigation';
import { Suspense, useCallback } from 'react';

import { api } from '../../api';

/**
 * 重置密码页。
 *
 * @returns the reset-password page markup
 */
export function ResetPasswordScreen() {
  return (
    <Suspense fallback={null}>
      <ResetPasswordContent />
    </Suspense>
  );
}

/**
 * 重置密码页的内容部分 —— ** 用了 `useSearchParams` **。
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
function ResetPasswordContent() {
  const t = useTranslate();
  const searchParams = useSearchParams();
  const token = searchParams.get('token') ?? '';

  const handleSubmit = useCallback(
    async (password: string) => {
      if (!token) return 'identity.error.resetLinkExpired';
      return api.resetPassword(token, password);
    },
    [token],
  );

  return (
    <AuthPage brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <AuthPanel
        title={t('identity.title.setNewPassword')}
        description={t('identity.subtitle.setNewPassword')}
        legal={
          <>
            {t('identity.hint.agreeToTerms')} <a href="/terms">{t('identity.link.terms')}</a> ·{' '}
            <a href="/privacy">{t('identity.link.privacy')}</a>
          </>
        }
      >
        <ResetPasswordForm onSubmit={handleSubmit} tokenExpired={!token} />
      </AuthPanel>
    </AuthPage>
  );
}
