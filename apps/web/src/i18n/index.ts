/* *
 * 登录站的文案表。
 *
 * ======================================================================
 * 文案从哪来
 * ======================================================================
 *
 * ** 认证相关的文案在 `@scholarspace/identity-ui/messages` 里 **——
 *   ** 那是 identity 仓自己的包 **，
 *   ** 12 种界面语言都在那儿 **。
 *
 * ** 这里只补「壳」需要的 key **——
 *   ** 也就是不属于认证流程、但登录站也要显示的那几个 **。
 *
 * ======================================================================
 * 为什么要合并进 namespaces
 * ======================================================================
 *
 * `ScholarSpaceProvider` 的 `namespaces` 形如：
 * ```
 * { identity: { 'zh-CN': { 'identity.title.signIn': '登录' }, ... } }
 * ```
 * ** 键是「locale → key → 文案」**——
 *   ** 不是「namespace → key → 文案」**。
 */

import { IDENTITY_MESSAGES } from '@scholarspace/identity-ui/messages';

/** 登录站自己的文案（认证文案在 identity-ui 包里）。 */
export const APP_MESSAGES: Record<string, Record<string, string>> = {
  'zh-CN': {
    'app.footer.copyright': '© {year} ScholarSpace',
  },
  'en-US': {
    'app.footer.copyright': '© {year} ScholarSpace',
  },
};

/**
 * 给 `ScholarSpaceProvider` 用的 namespaces。
 *
 * ⚠️ ** 认证文案必须在最前面 **——
 *   ** 合并是「后者覆盖前者」**，
 *   ** 所以认证的 key 要保证不被壳的 key 盖掉 **。
 */
export const IDENTITY_NAMESPACES = {
  identity: IDENTITY_MESSAGES,
  app: APP_MESSAGES,
};
