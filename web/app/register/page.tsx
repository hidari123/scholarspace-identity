'use client';

/**
 * 注册页。
 *
 * ⚠️ **为什么是 client 组件** ——
 *   表单输入和校验要即时反馈。
 *
 * ⚠️ **但 SEO 不受影响** ——
 *   client 组件在 SSR 阶段也会被服务端渲染。
 */

import {
  type SignInFormValues,
  type SignInMethod,
  SignUpForm,
} from '@scholarspace/identity-ui';
import { AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

import { api } from '../../src/api';

export default function SignUpPage() {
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

  // ⚠️ **发邮箱验证码** ——
  //   后端发信，组件只管等结果。
  const handleSendEmailCode = useCallback(async (email: string) => {
    await api.sendEmailCode(email);
  }, []);

  return (
    <AuthPage
      brand={<SiteBrand />}
      topRight={<SiteUserTrigger label="注册" />}
      footer={<span>© 2026 ScholarSpace</span>}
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
