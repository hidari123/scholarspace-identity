'use client';

/**
 * 全局错误页 —— 根布局自己抛错。
 *
 * ** 必须自带 `<html>` **——
 *   ** 根布局坏了，Next 只能把它整个替换掉 **。
 *
 * ⚠️ ** 所以它不能用 `ErrorPageShell` 组件 **——
 *   ** 那个组件不带 `<html>` **。
 *   ** `GlobalErrorPage` 模板内部** 复用了同一套类名 **，
 *   ** 视觉保持一致 **。
 */

import { AuthFooter, GlobalErrorPage, SiteBrand } from '@scholarspace/ui';

export default function Page() {
  return <GlobalErrorPage brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />} />;
}
