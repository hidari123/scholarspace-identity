/**
 * 404 页 —— URL 匹配不到。
 *
 * ⚠️ ** 登录站是「单站形态」**——
 *   ** 站里只有登录/注册，** 没有多页面导航 **，
 *   ** 所以错误页用「独立错误页」**——
 *   ** 品牌 + 整页内容 + 法务行，** 不要卡片 **。
 *
 * ** 为什么不用 `AuthPage` **——
 *   ** `AuthPage` 的中间是「卡片」**（** `.ss-auth-panel` **），
 *   ** 错误页是空的页面，** 中间浮个方块像弹窗 **。
 *
 * ** 错误页的本体在 `@scholarspace/ui` 里 **——
 *   ** 所有站的错误页长得一样 **，
 *   ** 只是外层壳按「形态」套一层 **。
 */

import { AuthFooter, ErrorPageShell, NotFoundPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';

export default function Page() {
  return (
    <ErrorPageShell
      brand={<SiteBrand />}
      footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}
      topRight={<SiteUserTrigger label="登录" />}
    >
      <NotFoundPage />
    </ErrorPageShell>
  );
}
