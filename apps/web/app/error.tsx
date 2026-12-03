'use client';

/**
 * 错误页 —— 某个页面渲染时抛错。
 *
 * ** 必须是 client 组件 **——
 *   ** Next 的 `error.tsx` 靠 `reset` 重新渲染 **，
 *   ** 而 `reset` 只有 client 才有 **。
 *
 * ⚠️ ** 用「独立错误页」的壳 **——
 *   ** 登录站是「单站形态」**，
 *   ** 错误页要整页，** 不要卡片 **。
 */

import { AuthFooter, ErrorBoundaryPage, ErrorPageShell, SiteBrand } from '@scholarspace/ui';

export default function Page() {
  return (
    <ErrorPageShell brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <ErrorBoundaryPage />
    </ErrorPageShell>
  );
}
