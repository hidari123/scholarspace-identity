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

import { MfaChallengeForm, SignInForm } from '@scholarspace/identity-ui';
import type { SignInFormValues, SignInMethod } from '@scholarspace/identity-ui/validation';
import { AuthFooter, AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useRouter } from 'next/navigation';
import { useCallback, useState } from 'react';

import { api } from '../../api';
import * as mfaApi from '../../api/mfa';

/**
 * 登录页。
 *
 * @returns the login page markup
 */
export function SignInScreen() {
  const router = useRouter();

  //  ⚠️ ⚠️ ⚠️ MFA 挑战状态 ⚠⚠️ ⚠═
  //   ** 登录时后端发现「这个账号开了 MFA」**，
  //   ** ** 就**不发会话**，** 改发一个挑战 **。
  //   ** ⇒ 这里接住挑战，** 走完第二道再跳门户 **。
  const [mfaChallenge, setMfaChallenge] = useState<string | undefined>(undefined);
  const [mfaMethods, setMfaMethods] = useState<string[]>([]);

  // ⚠️ **提交 —— 成功后跳回主站**
  //   第三方方式不走这个回调（走 onThirdParty），
  //   所以这里只处理 email / sms。
  const handleSubmit = useCallback(
    async (method: SignInMethod, values: SignInFormValues) => {
      const errorKey = await api.signIn(method, values);
      if (errorKey) return errorKey;

      //  ⚠️ ⚠️ ⚠️ 没拿到会话 **——
      //   ** ** 说明后端要 MFA **。
      const challenge = api.takePendingMfaChallenge();
      if (challenge) {
        //  ** ⚠️ ⚠️ ⚠️ 方法是**登录响应里带回来的** **——
        //   ** ** 因为 MFA 闸门**没发 cookie** **，
        //   ** ** **没法用会话去问 `/mfa/methods`** **。
        setMfaMethods(api.takePendingMfaMethods());
        setMfaChallenge(challenge);
        return undefined;
      }

      router.push('/');
      return undefined;
    },
    [router],
  );

  //  ⚠️ ⚠️ ⚠️ MFA 验证 ⚠⚠️ ⚠═
  //   ** 走完第二道 **才**换到正式会话 **。
  const handleMfaVerify = useCallback(
    async (method: 'webauthn' | 'totp', payload: { code?: string; credential?: unknown }) => {
      if (!mfaChallenge) return 'identity.error.unknown';

      try {
        if (method === 'webauthn') {
          //  ** ⚠️ 先拿后端的 challenge **，
          //   ** ** 再调浏览器的 WebAuthn API **。
          const options = await mfaApi.beginWebAuthnAuthentication();
          const credential = await mfaApi.getCredential(options);
          await mfaApi.completeMfa(
            mfaChallenge,
            'webauthn',
            '',
            credential as mfaApi.PublicKeyCredentialJson,
          );
        } else {
          await mfaApi.completeMfa(mfaChallenge, 'totp', payload.code ?? '');
        }
      } catch (error) {
        return error instanceof mfaApi.MfaApiError ? error.message : 'identity.error.unknown';
      }

      setMfaChallenge(undefined);
      router.push('/');
      return undefined;
    },
    [mfaChallenge, router],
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
      {mfaChallenge ? (
        <MfaChallengeForm
          loading={false}
          methods={mfaMethods}
          onCancel={() => setMfaChallenge(undefined)}
          onVerify={handleMfaVerify}
        />
      ) : (
        <SignInForm
          onSubmit={handleSubmit}
          onThirdParty={handleThirdParty}
          onSwitchToSignUp={() => router.push('/register')}
          //  ** 「忘记密码」跳真的路由 **——
          //   ** 之前那个 `href="#forgot-password"` 是个死锚点 **，
          //   ** 点什么都没有发生 **。
          onForgotPassword={() => router.push('/forgot-password')}
        />
      )}
    </AuthPage>
  );
}
