import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    /**
     *  ** 保留 junction 的路径，别解析成真实路径 **——
     *
     *  ** 为什么 **——
     *   ** `@scholarspace/ui` 是 junction 挂进来的（** 指向主仓的 `packages/ui` **）**。
     *   ** Vite 默认会把 junction 解析成「真实路径」 **——
     *   ** 于是它的 `react` 就按「主仓」的 `node_modules` 解析 **，
     *   ** 而本包的测试按「本仓」的 `node_modules` 解析 **——
     *   ** 结果跑起来是 **两份 React** **。
     *
     *  ** 后果 **——
     *   ** `createContext` 出来的对象不是同一个 **，
     *   ** Provider 提供的值组件读不到 **：
     * ```
     * TypeError: Cannot read properties of null (reading 'useContext')
     * ```
     *
     *  ** 保留符号链接 **——
     *   ** 它的依赖就全从本仓解析 **，
     *   ** React 只有一份 **。
     */
    preserveSymlinks: true,
  },
  test: {
    globals: true,
    environment: 'jsdom',
    //  **准备 jsdom 缺的浏览器 API**（matchMedia / IntersectionObserver / ResizeObserver）
    setupFiles: ['./src/test-setup.ts'],
    include: ['src/**/*.{test,spec}.{ts,tsx}', 'tests/**/*.{test,spec}.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/index.ts'],
      thresholds: {
        lines: 70,
        functions: 70,
        branches: 60,
        statements: 70,
      },
    },
  },
});
