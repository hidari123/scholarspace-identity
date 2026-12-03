'use client';

/**
 * 首次登录补资料页的交互部分。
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

import { AuthPanel, SignUpForm } from '@scholarspace/identity-ui';
import { AuthFooter, AuthPage, SiteBrand, useTranslate } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../../api';

/**
 * 首次登录补资料页。
 *
 * @returns the onboarding page markup
 */
export function OnboardingScreen() {
  const t = useTranslate();
  const router = useRouter();

  const handleSubmit = useCallback(
    async (method: Parameters<typeof api.signUp>[0], values: Parameters<typeof api.signUp>[1]) => {
      const errorKey = await api.signUp(method, values);
      if (errorKey) return { code: errorKey };

      //  ** 补完了 **——  ** 回主站 **。
      router.push('/');
      return undefined;
    },
    [router],
  );

  return (
    <AuthPage brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <AuthPanel
        title={t('identity.title.completeProfile')}
        description={t('identity.subtitle.completeProfile')}
      >
        <SignUpForm onSubmit={handleSubmit} defaultMethod="email" />
      </AuthPanel>
    </AuthPage>
  );
}
