/* *
 * 管理面板的配置 —— ** 跟 identity 那边共用一套解析逻辑 **。
 *
 * ======================================================================
 * ⚠️ 为什么直接用 `resolveConfig`
 * ======================================================================
 *
 * ** 跟 identity 仓的 `packages/auth-client` **是同一套规则 **——
 * ** ** ** ** 「改一个地址就能切部署形态」**。
 *
 * ** ⇒ ** ** 不重写一遍**，
 * ** ** * * ** ** 免得两边慢慢跑偏 **。
 */

/** 配置解析。*/
export {
  type ConfigSource,
  type DeploymentMode,
  type RegistrationMode,
  resolveConfig,
} from '@scholarspace/auth-client';

/** 站点 origin。*/
export const SITE_ORIGIN =
  process.env.NEXT_PUBLIC_SITE_ORIGIN ?? process.env.SITE_ORIGIN ?? 'http://127.0.0.1:3000';

/** identity 服务地址（** 服务端用 **）。*/
export const IDENTITY_URL =
  process.env.IDENTITY_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/** auth 服务地址（** 服务端用 **）。*/
export const AUTH_URL = process.env.SCHOLARSPACE_AUTH_URL ?? 'http://127.0.0.1:8001';
