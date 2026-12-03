'use client';

/**
 * 注册页的交互部分。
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

import { SignUpForm } from '@scholarspace/identity-ui';
import type { SignInFormValues, SignInMethod } from '@scholarspace/identity-ui/validation';
import { AuthFooter, AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../../api';

/**
 * 注册页。
 *
 * @returns the sign-up page markup
 */
export function SignUpScreen() {
  const router = useRouter();

  const handleSubmit = useCallback(
    async (method: SignInMethod, values: SignInFormValues) => {
      const errorKey = await api.signUp(method, values);
      if (errorKey) return { code: errorKey };

      router.push('/');
      return undefined;
    },
    [router],
  );

  // ⚠️ **第三方注册 —— 先拿授权地址，再跳**
  //   ** 跟登录页同一套逻辑 **——
  //   ** 失败返回错误码，** 交给表单显示 **。
  const handleThirdParty = useCallback(
    async (method: 'wechat' | 'google' | 'github') => {
      if (method === 'wechat') {
        router.push('/wechat');
        return undefined;
      }

      const authorizeUrl = await api.fetchOAuthAuthorize(method);
      if (!authorizeUrl || authorizeUrl.startsWith('identity.')) {
        return authorizeUrl ?? 'identity.error.unknown';
      }

      window.location.href = authorizeUrl;
      return undefined;
    },
    [router],
  );

  // ⚠️ **发邮箱验证码** —— 后端发信，组件只管等结果。
  const handleSendEmailCode = useCallback(async (email: string) => {
    await api.sendEmailCode(email);
  }, []);

  return (
    <AuthPage
      brand={<SiteBrand />}
      topRight={<SiteUserTrigger label="注册" />}
      footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}
    >
      <SignUpForm
        onSubmit={handleSubmit}
        onThirdParty={handleThirdParty}
        onSendEmailCode={handleSendEmailCode}
        onSwitchToSignIn={() => router.push('/')}
      />
    </AuthPage>
  );
}
