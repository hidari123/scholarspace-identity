/**
 * OAuth 回调页。
 *
 * ⚠️ **这是服务端组件** ——
 *   OAuth 的 code 换 token 必须走服务端（不能把 client_secret 暴露给浏览器）。
 *
 * ⚠️ **流程** ——
 *   1. 提供方把用户带回来，带上 `?code=xxx&state=xxx`
 *   2. 服务端拿 code 换 token
 *   3. 设好 cookie，重定向回主站
 */

import { redirect } from 'next/navigation';

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8001';

export interface OAuthCallbackPageProps {
  /** 路由参数（Next 16 里是 Promise）。 */
  params: Promise<{ provider: string }>;
  /** 查询参数（Next 16 里是 Promise）。 */
  searchParams: Promise<{ code?: string; state?: string; error?: string }>;
}

export default async function OAuthCallbackPage({
  params,
  searchParams,
}: OAuthCallbackPageProps) {
  const { provider } = await params;
  const query = await searchParams;

  // ⚠️ **提供方返回了错误** —— 直接回登录页。
  if (!query.code || query.error) {
    redirect(`/?error=${encodeURIComponent(query.error ?? 'oauth_failed')}`);
  }

  // ⚠️ **服务端换 token** ——
  //   这一步不能放客户端：client_secret 不能进浏览器。
  const redirectUri = `${process.env.NEXT_PUBLIC_SITE_ORIGIN ?? ''}/oauth/${provider}`;

  try {
    const response = await fetch(`${BASE}/api/v1/auth/oauth/${provider}/callback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ code: query.code, state: query.state, redirect_uri: redirectUri }),
    });

    if (!response.ok) {
      redirect('/?error=oauth_failed');
    }
  } catch {
    redirect('/?error=network');
  }

  // ⚠️ **换到了 token，cookie 已经设好** —— 回主站。
  redirect('/');
}
