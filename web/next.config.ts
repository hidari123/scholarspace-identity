/**
 * Next.js config —— 登录站。
 *
 * ⚠️ **为什么这里没有用共享基线** ——
 *   共享基线在主仓（packages/conventions/nextjs），
 *   而这个仓是独立的、单独部署的，
 *   所以配置在这里内联（内容与基线一致）。
 *
 * ⚠️ **transpilePackages 必须是 UI 包** ——
 *   不加的话 Next 会把 @scholarspace/ui 当外部包，
 *   不做源码转换，'use client' 边界和 Tailwind 扫描都会失效。
 */
import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // ⚠️ **UI 包必须从源码编译** ——
  //   npm 包的 dist 产物是拍平的，'use client' 边界会丢。
  transpilePackages: ['@scholarspace/ui'],

  // ⚠️ **standalone 输出** —— 镜像最小。
  output: 'standalone',

  reactStrictMode: true,
  poweredByHeader: false,

  // ⚠️ **⚠️ 不能加 optimizePackageImports: ['@scholarspace/ui']** ——
  //   它会把 barrel 导入改写成直接指向包内文件，绕过 exports 条件，
  //   于是又打到 dist/index.js，RSC 边界照样丢。
  experimental: {
    optimizePackageImports: ['antd'],
  },

  env: {
    NEXT_PUBLIC_SITE_ID: 'identity',
    NEXT_PUBLIC_API_BASE_URL:
      process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8001',
  },
};

export default nextConfig;
