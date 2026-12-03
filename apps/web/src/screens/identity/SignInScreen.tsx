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
import { AuthFooter, AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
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

  // ⚠️ **第三方登录 —— 先拿授权地址，再跳**
  //   ** 不能直接拼 URL 跳过去 **——
  //   ** 后端没起 / 第三方没配的话，
  //   ** 用户看到的只有「无法访问此网站」**，** 什么线索都没有 **。
  //   ** 先 fetch 一下，** 成功了才跳 **，
  //   ** 失败就把错误码返回给表单 **，** 表单显示成一条提示 **。
  const handleThirdParty = useCallback(
    async (method: 'wechat' | 'google' | 'github') => {
      if (method === 'wechat') {
        router.push('/wechat');
        return undefined;
      }

      const authorizeUrl = await api.fetchOAuthAuthorize(method);

      //  ** 返回的是错误码（i18n key）** ——
      //   ** 交给表单显示 **，** 不跳走 **——
      //   ** 跳走的话用户会丢掉已经填的邮箱和密码 **。
      if (!authorizeUrl || authorizeUrl.startsWith('identity.')) {
        return authorizeUrl ?? 'identity.error.unknown';
      }

      window.location.href = authorizeUrl;
      return undefined;
    },
    [router],
  );

  return (
    <AuthPage
      brand={<SiteBrand />}
      topRight={<SiteUserTrigger label="登录" />}
      footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}
    >
      <SignInForm
        onSubmit={handleSubmit}
        onThirdParty={handleThirdParty}
        onSwitchToSignUp={() => router.push('/register')}
        //  ** 「忘记密码」跳真的路由 **——
        //   ** 之前那个 `href="#forgot-password"` 是个死锚点 **，
        //   ** 点什么都没有发生 **。
        onForgotPassword={() => router.push('/forgot-password')}
      />
    </AuthPage>
  );
}
