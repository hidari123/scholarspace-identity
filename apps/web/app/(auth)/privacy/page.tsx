'use client';

/**
 * 隐私政策。
 *
 * ** 页面本体在 `@scholarspace/ui` 里 **——
 *   ** 所有站的条款长得一样 **，
 *   ** 而且**法务改一次只改一个地方 **。
 */

import { AuthFooter, ErrorPageShell, PrivacyPage, SiteBrand } from '@scholarspace/ui';

export default function Page() {
  return (
    <ErrorPageShell brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <PrivacyPage />
    </ErrorPageShell>
  );
}
