'use client';

/**
 * 管理面板首页。
 *
 * ⚠️ ** 为什么用 `SiteShell` **——
 *   「每个页面的整体ui是相同的呀」。
 *
 * @returns 渲染结果
 */
import { getSiteConfig, SiteShell, SiteUserMenu } from '@scholarspace/ui';

import { AdminPanelScreen } from '../src/screens/AdminPanelScreen';

export default function AdminPage() {
  const site = getSiteConfig('identity');

  return (
    <SiteShell
      config={site}
      user={
        <SiteUserMenu
          items={[{ key: 'home', label: '应用门户', onClick: () => undefined }]}
          name="管理员"
        />
      }
    >
      <AdminPanelScreen />
    </SiteShell>
  );
}
