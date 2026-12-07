/**
 * 应用的配置入口 —— **「所有地址从一处来」**。
 *
 * ======================================================================
 * ⚠️ 为什么要有这个文件
 * ======================================================================
 *
 * ** 以前每个 API 文件各读各的 **——
 * ```
 * src/api/index.ts        ← NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002'
 * src/api/mfa.ts          ← NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002'
 * src/api/session.ts      ← NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002'
 * src/api/consent.ts      ← NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002'
 * src/api/applications.ts ← NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002'
 * ```
 *
 * ** ⇒ 5 处一模一样的 fallback **——
 * ** ** ** ** 改一处**要改五处 **，
 * ** ** ** ** 漏一处**那个文件**行为就不一样 **。
 *
 * ** ⇒ 解析逻辑收进 `@scholarspace/auth-client` **——
 * ** ** ** ** 那个包**是各站共用的 **，
 * ** ** ** ** 规则**只写一遍 **，
 * ** ** ** ** 各站**不会写出不同的行为 **。
 *
 * ======================================================================
 * ⚠️ 为什么这个文件是「前端专用」
 * ======================================================================
 *
 * ** `auth-client` 里有 secret **（** `clientSecret` **）——
 * ** ** ** ** 那个**只能在服务端 import **。
 *
 * ** ⇒ 这里只 import **不含 secret 的那部分** **——
 * ** ** ** ** `config.ts` **是纯函数，**没 secret **。
 */

import { browserBaseUrl, resolveConfig } from '@scholarspace/auth-client';

/**
 * 当前应用的配置。
 *
 * ⚠️ ** ⚠️ 为什么在模块级算一次 **——
 * ** ** ** ** 每个请求都重算**浪费 **，
 * ** ** ** ** 而且**解析结果不会变 **。
 *
 * ⚠️ ** ⚠️ 为什么 `env` 要显式传 **——
 * ** ** ** ** Next.js 只把 `NEXT_PUBLIC_*` 注入客户端 **，
 * ** ** ** ** 直接读 `process.env` **在浏览器里**只有那几个变量 **。
 *
 * ⚠️ ** ⚠️ `process.env.NEXT_PUBLIC` **在浏览器里**是个对象 **——
 * ** ** ** ** 里面的 key **不带 `NEXT_PUBLIC_` 前缀 **，
 * ** ** ** ** 所以**要原样传进去 **（** 解析器会剥前缀 **）。
 */
/**
 * `process.env.NEXT_PUBLIC` 在 Next.js 运行时是个对象，
 * ** ⚠️ ** 但 TypeScript 把它标成了 `string` **——
 * ** ** ** ** 所以这里**得自己判一次 **，
 * ** ** ** ** 免得在**非 Next.js 环境**（** 单元测试 **）里拿到一个字符串 **。
 */
function readPublicEnv(): Record<string, string | undefined> | undefined {
  const raw = process.env.NEXT_PUBLIC as unknown;
  if (raw && typeof raw === 'object') {
    return raw as Record<string, string | undefined>;
  }
  return undefined;
}

const config = resolveConfig({
  ...process.env,
  ...(readPublicEnv() ? { NEXT_PUBLIC: readPublicEnv() } : {}),
});

/**
 * 浏览器该打的后端地址。
 *
 * ⚠️ ** 有 `NEXT_PUBLIC_SITE_API_URL` **⇒ ** ** 走本站代理 **（** 同源 **）；
 * ** ** ** ** 没有 **⇒ ** ** 直连 identity **（** 跨域 **）。
 */
export const API_BASE = browserBaseUrl(config);

/**
 * identity 服务的地址 —— ** 服务端用 **。
 *
 * ⚠️ ** ⚠️ 这个值**能进浏览器 **——
 * ** ** ** ** 地址**不是 secret **，
 * ** ** ** ** 但**它不该出现在客户端包里 **（** 内部部署时是内网地址 **）。
 */
export const IDENTITY_URL = config.identityUrl;

/**
 * auth 服务的地址 —— ** 服务端用 **。
 *
 * ⚠️ ** 「你能做什么」的服务在组装仓 **。
 */
export const AUTH_URL = config.authUrl;

/**
 * 部署形态 —— ** `development` / `hosted` / `self-hosted` **。
 */
export const DEPLOYMENT_MODE = config.mode;

/**
 * 注册模式 —— ** `open` / `invite` / `closed` **。
 */
export const REGISTRATION_MODE = config.registration;

/**
 * 这个站的 client id。
 */
export const SITE_CLIENT_ID = config.siteClientId;

/**
 * 这个站的 origin。
 */
export const SITE_ORIGIN = config.siteOrigin;
