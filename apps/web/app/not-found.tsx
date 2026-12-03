/**
 * 404 页 —— URL 匹配不到。
 *
 * ⚠️ ** 登录站的 404 用「认证页」的壳 **——
 *   ** 登录站没有侧栏 **（** 跟主仓不一样 **），
 *   ** 用 `AuthPage` 才是这一站的视觉语言 **。
 *
 * ** 错误页的本体在 `@scholarspace/ui` 里 **——
 *   ** 所有站的错误页长得一样 **，
 *   ** 只是外层壳按站的风格套一层 **。
 */

import { AuthPage, NotFoundPage, SiteBrand } from '@scholarspace/ui';

export default function Page() {
  return (
    <AuthPage brand={<SiteBrand />} footer={<span>© 2026 ScholarSpace</span>}>
      <NotFoundPage />
    </AuthPage>
  );
}
