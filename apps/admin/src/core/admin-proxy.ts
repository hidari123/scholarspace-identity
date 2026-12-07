/* *
 * 管理数据的代理 —— ** 浏览器 → 这里 → identity **。
 *
 * ======================================================================
 * ⚠️ 为什么多这一层
 * ======================================================================
 *
 * ** identity 的管理端点**只认**网关签名 **——
 * ** ** ** ** ** 浏览器**没有密钥 **，
 * ** ** * * ** ** 密钥**也**不能进浏览器 **。
 *
 * ** ⇒ ** 这一层在服务端 **：
 * ```
 * 浏览器 → /api/admin/users （本 app，无密钥）
 *        → 加上网关签名 → identity:8002/api/v1/admin/users
 * ```
 *
 * ======================================================================
 * ⚠️ ⚠️ ⚠️ 谁能调这一层
 * ======================================================================
 *
 * ** 这一层**必须有**自己的身份检查 **——
 * ** ** * ** ** 不然**就是个**裸代理 **，
 * ** ** * * * ** 任何人都能**借它**调 identity 的管理端点 **。
 *
 * ** ⇒ ** 靠 **identity 的会话 cookie **——
 * ** ** * * ** ** 没登录就 401 **。
 */

import { cookies } from 'next/headers';

import { IDENTITY_URL } from '../core/config';
import { getGatewaySecret, signGatewayHeaders, toHttpHeaders } from '../core/gateway';

/** identity 的会话 cookie 名。*/
const SESSION_COOKIE = 'scholarspace_session';

/**
 * 拿到当前登录用户的 ID。
 *
 * ⚠️ ** ⚠️ ⚠️ 为什么不是直接用 cookie 里的 session token **——
 *
 * ** session token **是** opaque 的 **——
 * ** ** * * ** 它**只是**一个哈希的索引 **，
 * ** ** * * ** ** 拿它**没法推算出 user_id **。
 *
 * ** ⇒ ** 必须**问 identity 「这个会话是谁」**。
 *
 * @returns 用户 ID；没登录返回空串
 */
async function currentUserId(): Promise<string> {
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value ?? '';
  if (!token) {
    return '';
  }

  const response = await fetch(`${IDENTITY_URL}/api/v1/auth/session/me`, {
    headers: { Cookie: `${SESSION_COOKIE}=${token}` },
    cache: 'no-store',
  });

  if (!response.ok) {
    return '';
  }

  const body = (await response.json()) as { user_id?: string };
  return body.user_id ?? '';
}

/**
 * 代理一次管理请求。
 *
 * @param path identity 上的路径
 * @param init 额外参数
 * @returns 响应
 */
export async function proxyToIdentity(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const userId = await currentUserId();
  if (!userId) {
    return Response.json(
      { code: 'not_authenticated', message: '未登录' },
      { status: 401 },
    );
  }

  const headers = toHttpHeaders(
    signGatewayHeaders(userId, ['platform_admin'], getGatewaySecret()),
  );

  const response = await fetch(`${IDENTITY_URL}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init.headers as Record<string, string> | undefined),
    },
    cache: 'no-store',
  });

  const body = await response.text();

  return new Response(body, {
    status: response.status,
    headers: { 'Content-Type': 'application/json' },
  });
}
