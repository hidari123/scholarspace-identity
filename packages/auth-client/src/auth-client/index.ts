/**
 * `@scholarspace/auth-client` —— **「一次登录，全站通行」的客户端**。
 *
 * ======================================================================
 * 这个包解决什么
 * ======================================================================
 *
 * ** 5 个站都要同一套跨站登录逻辑 **——
 * ** ** 各写一遍必然写出 5 种 **，
 * ** ** 安全漏洞和边界 case 都会漏 **。
 *
 * ** ⇒ 收进这个包，** 一处实现，5 个站共用 **。
 *
 * ======================================================================
 * ⚠️ 只在「服务端」用
 * ======================================================================
 *
 * ** `clientSecret` 绝不能进浏览器 **——
 * ** ** 任何拿到 secret 的人都能冒名换票 **。
 *
 * ** ⇒ ** 不要**在 `'use client'` 的组件里 import 这个包 **。
 *
 * ======================================================================
 * 典型用法
 * ======================================================================
 *
 * ```ts
 * import { AuthClient, createSession, findSession } from '@scholarspace/auth-client';
 *
 * // ① 浏览器该去哪儿（** 未登录时 **）
 * const client = new AuthClient({
 *   identityUrl: process.env.IDENTITY_URL!,
 *   site: {
 *     clientId: process.env.SITE_CLIENT_ID!,
 *     clientSecret: process.env.SITE_CLIENT_SECRET!,
 *     redirectUri: `${process.env.SITE_ORIGIN}/auth/callback`,
 *   },
 * });
 *
 * redirect(client.authorizeUrl(randomState));
 *
 * // ② 回调时换票（** 服务端 **）
 * const grant = await client.exchange({ code, state });
 *
 * // ③ 建「本站自己的会话」
 * const { token } = await createSession(store, { userId: grant.userId });
 * ```
 */

export {
  AuthClient,
  type AuthClientOptions,
} from './client';
export {
  browserBaseUrl,
  type ConfigSource,
  DEPLOYMENT_MODES,
  type DeploymentMode,
  REGISTRATION_MODES,
  type RegistrationMode,
  type ResolvedConfig,
  resolveConfig,
  trimUrl,
} from './config';
export {
  buildClearSessionCookie,
  buildSessionCookie,
  type CookieOptions,
  readCookie,
} from './cookie';
export {
  type CreatedSession,
  type CreateSessionOptions,
  createSession,
  findSession,
  generateSessionToken,
  hashSessionToken,
  type Session,
  type SessionStore,
  safeCompareHash,
} from './session';
export {
  AuthClientError,
  type AuthorizeResponse,
  type ErrorBody,
  type SessionGrant,
  type SiteCredentials,
} from './types';
