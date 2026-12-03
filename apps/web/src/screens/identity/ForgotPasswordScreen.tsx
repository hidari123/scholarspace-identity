'use client';

/**
 * 找回密码页的交互部分。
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

import { AuthPanel, ForgotPasswordForm } from '@scholarspace/identity-ui';
import { AuthFooter, AuthPage, SiteBrand, SiteUserTrigger, useTranslate } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../../api';

/**
 * 找回密码页。
 *
 * @returns the forgot-password page markup
 */
export function ForgotPasswordScreen() {
  const t = useTranslate();
  const router = useRouter();

  const handleSubmit = useCallback(async (email: string) => {
    //  ** 后端不存在这个邮箱时也返回成功 **——
    //   ** 组件会显示统一的成功提示 **。
    return api.requestPasswordReset(email);
  }, []);

  return (
    <AuthPage
      brand={<SiteBrand />}
      topRight={<SiteUserTrigger label={t('identity.action.backToSignIn')} />}
      footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}
    >
      <AuthPanel
        title={t('identity.title.resetPassword')}
        description={t('identity.subtitle.resetPassword')}
        legal={
          <>
            {t('identity.hint.agreeToTerms')} <a href="/terms">{t('identity.link.terms')}</a> ·{' '}
            <a href="/privacy">{t('identity.link.privacy')}</a>
          </>
        }
      >
        <ForgotPasswordForm onSubmit={handleSubmit} onBack={() => router.push('/')} />
      </AuthPanel>
    </AuthPage>
  );
}
