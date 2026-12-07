/**
 * Next.js config for the identity site.
 *
 * ⚠️ ** 跟主仓一样，⚠️ ** 配置来自共享基线 **——
 *   ** 只有站点相关的东西在这里覆盖 **。
 */

import path from 'node:path';
import { resolveConfig } from '@scholarspace/auth-client';
import { createNextConfig } from '../../../scholarspace/packages/conventions/nextjs/next.config.base';

/**
 * ⚠️ ** 地址从统一配置来 **——
 *   ** ** 解析规则**跟前端**完全一致 **，
 *   ** ** ** 不会出现「前端连 A 后端连 B」**。
 */
const config = resolveConfig(process.env);

export default createNextConfig({
  siteId: 'identity',
  backendUrl: config.identityUrl,
  overrides: {
    /**
     * ⚠️ ** 两个包都要 transpile **——
     *   ** 它们导出的是源码 **，** Next 得自己编译 **，
     *   ** 否则 `'use client'` 边界会失效 **。
     */
    transpilePackages: [
      '@scholarspace/ui',
      '@scholarspace/identity-ui',
      '@scholarspace/auth-client',
    ],

    /**
     *  ** `outputFileTracingRoot` 指向仓根 **——
     *   ** app 在 `apps/web`，** 但依赖（`packages/ui`、`ui`）在仓根 **，
     *   ** 不指过去的话 standalone 产物会漏文件 **。
     */
    outputFileTracingRoot: path.resolve(process.cwd(), '..', '..'),
  },
});
