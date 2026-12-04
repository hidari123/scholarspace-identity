import { defineConfig } from 'tsup';

export default defineConfig({
  /**
   *  ** 入口 **——
   *  ** `index.ts` 是唯一的入口 **。
   *
   *  ** ⚠️ 这个包**没有**子入口 **——
   *  ** ** 它很小 **（** 一个类 + 几个函数 **）**，
   *  ** ** 拆开反而让「改一个文件要同步改两个入口」 **。
   */
  entry: {
    index: 'src/auth-client/index.ts',
  },
  format: ['esm'],
  dts: true,
  sourcemap: true,
  clean: true,
  treeshake: true,
  /**
   *  ** ⚠️ `node:crypto` 是 Node 内置模块 **——
   *  ** ** 不能打进产物 **（** 每个浏览器都要自带一份 crypto **）。
   */
  external: ['node:crypto'],
});
