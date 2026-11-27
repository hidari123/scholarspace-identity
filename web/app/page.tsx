'use client';

/**
 * 登录页。
 *
 * ⚠️ **为什么是 client 组件** ——
 *   表单输入和校验要即时反馈，只能在 client 跑。
 *
 * ⚠️ **但 SEO 不受影响** ——
 *   client 组件在 SSR 阶段也会被服务端渲染，
 *   HTML 里依然有完整的表单骨架。
 *
 * ⚠️ **API 调用由页面注入** ——
 *   `@scholarspace/identity-ui` 的 `SignInForm` 不绑死后端，
 *   这里把 API 实现传进去。
 */

import {
  type SignInFormValues,
  type SignInMethod,
  SignInForm,
} from '@scholarspace/identity-ui';
import { AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../src/api';

export default function SignInPage() {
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
