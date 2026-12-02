'use client';

/**
 * AntD 样式 SSR 注入 —— Next.js App Router 的胶水层。
 *
 * ======================================================================
 * 为什么这个文件在 apps/web 而不是 packages/ui
 * ======================================================================
 *
 * `useServerInsertedHTML` 是 Next.js 特有的 API。
 * packages/ui 是「框架无关」的设计系统 —— 它只有 antd + motion 两个依赖，
 * 不应该绑死 Next.js。
 *
 * 所以拆成两层：
 * - packages/ui：建 cache、提供 StyleProvider、暴露「怎么抽 CSS」
 * - apps/web：按 Next.js 的方式把 CSS 插进 <head>
 *
 * 其他站（如果不用 Next.js）照这个模式写自己的一小段胶水就行。
 */

import { extractAntdStyle, useAntdStyleCache } from '@scholarspace/ui';
import { useServerInsertedHTML } from 'next/navigation';
import type { ReactNode } from 'react';

export interface AntDHeadStylesProps {
  children?: ReactNode;
}

/**
 * 把 AntD 的组件样式插进 <head>。
 *
 * 实测（禁用 JS 打开页面 = 纯服务端输出）：
 * - 接入前：按钮背景 rgba(0,0,0,0)、圆角 0px、内联样式只有 5.5 KB
 * - 接入后：服务端就带上完整的 AntD 样式
 *
 * 客户端不再重复注入 94 KB，首屏不再跳。
 *
 * 注意：这个组件必须在 `AntDStyleProvider` 里面 ——
 * AntD 组件在渲染时会把样式注册进 cache，
 * 只有在同一个 cache 里，extractStyle 才抽得到。
 */
export function AntDHeadStyles({ children }: AntDHeadStylesProps) {
  //  ** 从 Context 拿 cache** ——  **和 Provider 内部用的是同一个**。
  //  ** 不能自己新建** ——  **那抽出来的 CSS 和实际注册的对不上**。
  const cache = useAntdStyleCache();

  // useServerInsertedHTML 只在服务端执行 —— 客户端不会跑。
  useServerInsertedHTML(() => {
    if (!cache) return null;

    const css = extractAntdStyle(cache);
    if (!css) return null;

    //  ** 为什么必须是 `dangerouslySetInnerHTML`** ——
    //    **`extractStyle` 返回的是「完整的 `<style ...>...</style>` 字符串」**：
    //    ```js
    //      // @ant-design/cssinjs/es/util/index.js
    //      return `<style ${attrStr}>${style}</style>`;
    //    ```
    //    ** 如果用 `<style>{css}</style>`， React 会把里头的 `<style>`
    //    **转义成文本**（ `\<\73 tyle`）， **CSS 就废了** ——
    //    **实测症状： 按钮背景对了， 但圆角是 0px**（ **规则没生效**）。
    //
    //    ** 这是 AntD 官方 SSR 文档用的就是同一个写法**，
    //    **内容完全来自 AntD 自己， 不是外部输入**。
    //
    // biome-ignore lint/security/noDangerouslySetInnerHtml: AntD SSR 标准做法，内容由 cssinjs 生成
    return <style data-antd-ssr="" dangerouslySetInnerHTML={{ __html: css }} />;
  });

  return children;
}
