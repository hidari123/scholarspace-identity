/**
 * Next.js config for the identity site.
 *
 * ⚠️ ** 跟主仓一样，⚠️ ** 配置来自共享基线 **——
 *   ** 只有站点相关的东西在这里覆盖 **。
 */

import path from 'node:path';

import { createNextConfig } from '../../../scholarspace/packages/conventions/nextjs/next.config.base';

export default createNextConfig({
  siteId: 'identity',
  backendUrl: process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8001',
  overrides: {
    /**
     * ⚠️ ** 两个包都要 transpile **——
     *   ** 它们导出的是源码 **，** Next 得自己编译 **，
     *   ** 否则 `'use client'` 边界会失效 **。
     */
    transpilePackages: ['@scholarspace/ui', '@scholarspace/identity-ui'],

    /**
     *  ** `outputFileTracingRoot` 指向仓根 **——
     *   ** app 在 `apps/web`，** 但依赖（`packages/ui`、`ui`）在仓根 **，
     *   ** 不指过去的话 standalone 产物会漏文件 **。
     */
    outputFileTracingRoot: path.resolve(process.cwd(), '..', '..'),
  },
});
