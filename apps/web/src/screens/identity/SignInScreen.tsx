'use client';

/**
 * 登录页的交互部分。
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

import { SignInForm } from '@scholarspace/identity-ui';
import type { SignInFormValues, SignInMethod } from '@scholarspace/identity-ui/validation';
import { AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../../api';

/**
 * 登录页。
 *
 * @returns the login page markup
 */
export function SignInScreen() {
  const router = useRouter();

  // ⚠️ **提交 —— 成功后跳回主站**
  //   第三方方式不走这个回调（走 onThirdParty），
  //   所以这里只处理 email / sms。
  const handleSubmit = useCallback(
    async (method: SignInMethod, values: SignInFormValues) => {
      const errorKey = await api.signIn(method, values);
      if (errorKey) return errorKey;

      router.push('/');
      return undefined;
    },
    [router],
  );

  // ⚠️ **第三方登录 —— 跳到 OAuth 端点**
  const handleThirdParty = useCallback(
    (method: 'wechat' | 'google' | 'github') => {
      if (method === 'wechat') {
        router.push('/wechat');
        return;
      }
      window.location.href = api.oauthUrl(method);
    },
    [router],
  );

  return (
    <AuthPage
      brand={<SiteBrand />}
      topRight={<SiteUserTrigger label="登录" />}
      footer={<span>© 2026 ScholarSpace</span>}
    >
      <SignInForm
        onSubmit={handleSubmit}
        onThirdParty={handleThirdParty}
        onSwitchToSignUp={() => router.push('/register')}
      />
    </AuthPage>
  );
}
