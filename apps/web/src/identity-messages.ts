/* *
 * 身份站的文案表 —— ** 单独一个模块 **。
 *
 * ======================================================================
 * 为什么不能从 `@scholarspace/identity-ui` 的 barrel import
 * ======================================================================
 *
 * ** barrel（`index.ts`）同时导出两样东西 **：
 * - ** 组件 **（** `SignInForm` / `AuthPanel` …… **）—— ** 全是 client 组件 **；
 * - ** 文案表 **（** `IDENTITY_MESSAGES` **）—— ** 纯数据 **。
 *
 * ⚠️ ** 服务端组件 import barrel **，
 *   ** 会把那些 client 组件一起拉进服务端模块图 **——
 *   ** 而 client 组件的 `useState` / `useMemo` 在服务端渲染阶段 **，
 *   ** React 的 dispatcher 是 null **，
 *   ** `next build` 直接崩 **：
 * ```
 * TypeError: Cannot read properties of null (reading 'useMemo')
 * ```
 *
 * ** 所以文案表单独一个「纯数据」入口 **——
 *   ** `@scholarspace/identity-ui/messages` **，
 *   ** 服务端 / 客户端都能安全 import **。
 */

export { IDENTITY_LOCALES, IDENTITY_MESSAGES } from '@scholarspace/identity-ui/messages';
