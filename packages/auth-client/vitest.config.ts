import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    globals: true,
    /**
     *  ** ⚠️ 为什么是 `node` 而不是 `jsdom` **——
     *
     *  ** 这个包是「服务端专用」**——
     *    ** `clientSecret` 绝不能进浏览器 **。
     *
     *  ** ⇒ 测试也要在 node 环境跑 **——
     *    ** ** 顺便保证「这个包不会误用到 DOM API」**。
     */
    environment: 'node',
    include: ['src/**/*.{test,spec}.{ts,tsx}', 'tests/**/*.{test,spec}.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/auth-client/index.ts'],
      thresholds: {
        lines: 70,
        functions: 70,
        branches: 60,
        statements: 70,
      },
    },
  },
});
