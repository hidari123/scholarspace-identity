/**
 * 跨站回调页。
 *
 * ======================================================================
 * ⚠️ 这是服务端组件
 * ======================================================================
 *
 * ** 换票必须走服务端** ——
 * ** client_secret 不能进浏览器**。
 *
 * ======================================================================
 * 流程
 * ======================================================================
 *
 * ```
 * ① identity 把用户带回来，带上 ?code=xxx&state=xxx
 * ② 服务端拿 code 跟 identity 换身份
 * ③ 站的后端建本站会话 + 下发 cookie
 * ④ 回首页
 * ```
 */

import { redirect } from 'next/navigation';

import { establishSession, exchangeCode } from '@/core/cross-site';

export interface AuthCallbackPageProps {
  /** 查询参数（Next 16 里是 Promise）。 */
  searchParams: Promise<{ code?: string; state?: string; error?: string }>;
}

export default async function AuthCallbackPage({ searchParams }: AuthCallbackPageProps) {
  const query = await searchParams;

  //  ⚠️ **identity 返回了错误** —— 回登录页。
  if (!query.code || query.error) {
    redirect(`/?error=${encodeURIComponent(query.error ?? 'auth_failed')}`);
  }

  //  ⚠️ **服务端换票** ——
  //   这一步不能放客户端：client_secret 不能进浏览器。
  try {
    const identity = await exchangeCode(query.code, query.state ?? '');

    //  ** 让本站后端建会话 + 下发 cookie **。
    const ok = await establishSession(identity);
    if (!ok) {
      redirect('/?error=session_failed');
    }
  } catch {
    redirect('/?error=auth_failed');
  }

  redirect('/');
}
