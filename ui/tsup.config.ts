import { defineConfig } from 'tsup';

export default defineConfig({
  /**
   *  ** 两个入口 **：
   * - **`index`** —— ** 组件 **（** client 组件 **）；
   * - **`messages`** —— ** 纯文案数据 **。
   *
   * ⚠️ ** 为什么文案要单独一个入口 **——
   *   ** 服务端组件不能 import 含有 client 组件的 barrel **，
   *   ** 否则 `next build` 会在静态预渲染时崩 **：
   * ```
   * TypeError: Cannot read properties of null (reading 'useMemo')
   * ```
   *   ** 所以文案单独一个「纯数据」入口 **，
   *   ** 服务端和客户端都能安全 import **。
   */
  entry: {
    index: 'src/identity-ui/index.ts',
    messages: 'src/identity-ui/messages/index.ts',
  },
  format: ['esm'],
  dts: true,
  sourcemap: true,
  clean: true,
  treeshake: true,
  external: [
    'react',
    'react-dom',
    // ⚠️ @scholarspace/ui 是 peer —— 不打进产物
    '@scholarspace/ui',
  ],
});
