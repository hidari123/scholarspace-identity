'use client';

/**
 * 应用门户页 —— ** 登录后的那张卡片墙 **。
 *
 * ======================================================================
 * 为什么门户在 `/`
 * ======================================================================
 *
 * ** authentik 的模型 **：
 * > 「Application Dashboard shows an app when:
 * > ** 用户有访问权 + 应用有受支持的启动 URL + 「Hide from Application
 * > Dashboard」是关的 **。」
 *
 * ** ⇒ 门户是「登录之后的默认页面」**——
 *   ** 登录页移到 `/login` **，
 *   ** `/` 留给门户 **。
 *
 * ======================================================================
 * ⚠️ 为什么用 `SiteShell`
 * ======================================================================
 *
 * ** 用户的要求 **——
 *   「我就是要保证每个页面的整体ui是相同的呀」。
 *
 * ** ⇒ 门户不能用「裸的卡片墙」**——
 *   ** ** 必须跟其它站一样有顶栏、用户菜单、页脚 **。
 * ** ⇒ 顶栏 / 用户菜单都走 `packages/ui` 的组件 **，
 *   ** ** 样式自然一致 **。
 *
 * ======================================================================
 * ⚠️ 为什么数据在后端过滤
 * ======================================================================
 *
 * ** 前端只管「摆」**——
 *   ** 「用户能不能用这个应用」是**权限问题**，
 *   ** 权限判断必须在后端 **（** 前端判断等于没判断 **）。
 *
 * ** ⇒ 前端拿到的列表**已经过滤过了**。
 */

import {
  AppPortal,
  type AppPortalItem,
  getSiteConfig,
  SiteShell,
  SiteUserMenu,
} from '@scholarspace/ui';
import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import * as React from 'react';

import { fetchApplications } from '../../api/applications';
import { fetchCurrentUser, fetchLogout } from '../../api/session';

/**
 * 应用门户页。
 *
 * @returns 渲染结果
 */
export function AppPortalScreen() {
  const router = useRouter();

  const { data, isLoading, error } = useQuery({
    queryKey: ['identity', 'applications'],
    queryFn: fetchApplications,
    retry: false,
  });

  const { data: user } = useQuery({
    queryKey: ['identity', 'me'],
    queryFn: fetchCurrentUser,
    retry: false,
  });

  //  ** ⚠️ 没登录就跳登录页 **——
  //   ** 门户要登录才能看到「你能用哪些应用」**。
  React.useEffect(() => {
    if (error) {
      const status = (error as { status?: number }).status;
      if (status === 401) {
        router.replace('/login');
      }
    }
  }, [error, router]);

  const site = getSiteConfig('identity');

  return (
    <SiteShell
      config={site}
      user={
        <SiteUserMenu
          items={[
            { key: 'settings', label: '账号设置' },
            {
              key: 'logout',
              label: '退出登录',
              danger: true,
              onClick: () => {
                void fetchLogout().then(() => {
                  window.location.href = '/login';
                });
              },
            },
          ]}
          name={user?.display_name || user?.email || ''}
          subtitle={user?.email || ''}
        />
      }
    >
      <AppPortal
        error={error ? '应用列表加载失败，请稍后重试。' : undefined}
        items={(data ?? []) as AppPortalItem[]}
        loading={isLoading}
      />
    </SiteShell>
  );
}
