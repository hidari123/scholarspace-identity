/**
 * 跨站认证 —— **「一次登录，全站通行」的站这侧**。
 *
 * ======================================================================
 * 这个文件是「样板」
 * ======================================================================
 *
 * ** 其它站（paper / slides / orchestra / community）照抄这个文件就行 **——
 * ** ** 换的只有环境变量名 **。
 *
 * ======================================================================
 * ⚠️ 这是「服务端专用」的模块
 * ======================================================================
 *
 * ** `clientSecret` 绝不能进浏览器** ——
 * ** 任何拿到 secret 的人都能冒名换票**。
 *
 * ** ⇒ 不要在 `'use client'` 的组件里 import 这个文件**。
 *
 * ======================================================================
 * 三步流程
 * ======================================================================
 *
 * ```
 * ① 未登录 → 跳 identity 申请过站票      buildAuthorizeUrl()
 * ② 回调   → 拿 code 换身份              exchangeCode()
 * ③ 换到   → 建本站会话 + 下发 cookie      establishSession()
 * ```
 */

import { AuthClient } from '@scholarspace/auth-client';
import { cookies } from 'next/headers';

/** identity 服务的地址 —— ** 服务端专用 **。 */
const IDENTITY_URL =
  process.env.IDENTITY_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/** 本站的后端地址（** identity-http **）—— ** 站本地会话存在那儿 **。 */
const SITE_API_URL = process.env.SITE_API_URL ?? 'http://127.0.0.1:8002';

/** 本站自己的会话 cookie 名。 */
export const SESSION_COOKIE_NAME = 'scholarspace_site_session';

/**
 * 读本站的注册信息。
 *
 * ⚠️ **从环境变量读** —— client_secret 绝不能进代码库。
 *
 * @returns 注册信息
 */
function readSiteCredentials(): {
  readonly clientId: string;
  readonly clientSecret: string;
  readonly redirectUri: string;
} {
  const origin = process.env.NEXT_PUBLIC_SITE_ORIGIN ?? 'http://127.0.0.1:3111';

  return {
    clientId: process.env.SITE_CLIENT_ID ?? 'identity',
    clientSecret: process.env.SITE_CLIENT_SECRET ?? 'dev-secret',
    redirectUri: process.env.SITE_REDIRECT_URI ?? `${origin}/auth/callback`,
  };
}

/**
 * 建一个跨站客户端。
 *
 * @returns 客户端
 */
export function getAuthClient(): AuthClient {
  return new AuthClient({
    identityUrl: IDENTITY_URL,
    site: readSiteCredentials(),
  });
}

/**
 * 生成「浏览器该去哪儿」的地址。
 *
 * ⚠️ **state 要随机** —— 防 CSRF。
 *
 * @param state 站自己生成的 state
 * @returns 授权地址
 */
export function buildAuthorizeUrl(state: string): string {
  return getAuthClient().authorizeUrl(state);
}

/**
 * 生成一个防 CSRF 的 state。
 *
 * ⚠️ **用 `crypto.randomUUID`** —— 不用 `Math.random`。
 *
 * @returns state
 */
export function generateState(): string {
  return crypto.randomUUID();
}

/**
 * 拿授权码换身份。
 *
 * ⚠️ **这一步必须走服务端** —— client_secret 不能进浏览器。
 *
 * @param code 授权码
 * @param state 站自己生成的 state
 * @returns 用户身份
 */
export async function exchangeCode(
  code: string,
  state: string,
): Promise<{
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly roles: readonly string[];
}> {
  const grant = await getAuthClient().exchange({ code, state });
  return {
    userId: grant.userId,
    displayName: grant.displayName,
    email: grant.email,
    roles: grant.roles,
  };
}

/**
 * 让本站后端建会话 + 下发 cookie。
 *
 * ⚠️ **本站的会话存在本站的后端** ——
 * ** 各站独立部署 ⇒ 各站各存 **（** A 方案 **）。
 *
 * @param identity 用户身份
 * @returns 是否成功
 */
export async function establishSession(identity: {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly roles: readonly string[];
}): Promise<boolean> {
  const response = await fetch(`${SITE_API_URL}/api/identity/session/callback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: identity.userId,
      display_name: identity.displayName,
      email: identity.email,
      roles: [...identity.roles],
    }),
  });

  return response.ok;
}

/**
 * 读当前登录用户。
 *
 * ⚠️ **读的是本站的会话** —— 不是 identity 的。
 *
 * @returns 用户信息；没登录返回 null
 */
export async function getCurrentUser(): Promise<{
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly roles: readonly string[];
} | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE_NAME)?.value;

  if (!token) return null;

  const response = await fetch(`${SITE_API_URL}/api/identity/session/me`, {
    headers: { Cookie: `${SESSION_COOKIE_NAME}=${token}` },
    cache: 'no-store',
  });

  if (!response.ok) return null;

  const body = (await response.json()) as {
    user_id: string;
    display_name: string;
    email: string;
    roles: string[];
  };

  return {
    userId: body.user_id,
    displayName: body.display_name,
    email: body.email,
    roles: body.roles,
  };
}
