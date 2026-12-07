/**
 * Next.js config for the admin site.
 *
 * ⚠️ ** 跟共享基线一致 **——
 * ** ** ** ** 只有**站点相关**的东西**在这儿覆盖 **。
 */

import path from 'node:path';
import { resolveConfig } from '@scholarspace/auth-client';
import { createNextConfig } from '../../../scholarspace/packages/conventions/nextjs/next.config.base';

/**
 * ⚠️ ** 地址从统一配置来 **——
 * ** ** ** ** 解析规则**跟主工程**完全一致 **。
 */
const config = resolveConfig(process.env);

export default createNextConfig({
  siteId: 'identity',
  backendUrl: config.identityUrl,
  overrides: {
    /**
     * ⚠️ ** 三个包都要 transpile **——
     * ** ** ** ** ** 它们导出的是**源码 **，** ** ** ** Next 得自己编译 **。
     */
    transpilePackages: ['@scholarspace/ui', '@scholarspace/auth-client'],

    /**
     * ⚠️ ** `outputFileTracingRoot` **指向仓根 **——
     * ** ** ** ** ** app 在 `apps/admin` **，
     * ** ** * * ** ** 依赖**（** `packages/ui` **）**在仓根 **。
     */
    outputFileTracingRoot: path.resolve(process.cwd(), '..', '..'),
  },
});
