/**
 * AntD 的 SSR 样式提取。
 *
 * 为什么需要这个
 *   AntD v5 是 CSS-in-JS —— 样式在运行时注入 `<style>` 标签。
 *   SSR 阶段 React 不跑 effect，
 *   所以服务端渲染出来的 HTML 里一条 AntD 样式都没有。
 *
 *   表现
 *     · Tabs 的标签竖着排（因为 .ant-tabs-nav 没有 display: flex）
 *     · Input 没有边框
 *     · Button 是浏览器默认的灰色按钮
 *
 *   这就是「首屏闪一下」的根源 ——
 *   HTML 先出来（没样式），JS 加载完再把样式补上。
 *
 * 怎么修
 *   `@ant-design/cssinjs` 提供了 createCache + extractStyle。
 *   用 `useServerInsertedHTML` 在服务端把样式插进 HTML 流。
 */

'use client';

import { createCache, extractStyle, StyleProvider } from '@ant-design/cssinjs';
import { useServerInsertedHTML } from 'next/navigation';
import { useMemo, type ReactNode } from 'react';

export interface AntdStyleProviderProps {
  children: ReactNode;
}

/**
 * 给 AntD 套上 SSR 样式收集器。
 *
 * @param props the component props
 * @returns the provider
 */
export function AntdStyleProvider({ children }: AntdStyleProviderProps) {
  // ⚠️ **cache 必须每个组件树一份** ——
  //   共享的话并发请求会互相污染样式表。
  const cache = useMemo(() => createCache(), []);

  // ⚠️ **服务端渲染时把样式插进 HTML** ——
  //   `useServerInsertedHTML` 是 Next.js 专门为这种场景提供的：
  //   它在服务端渲染完成后、流式输出之前执行。
  useServerInsertedHTML(() => {
    const styleText = extractStyle(cache, true);
    if (!styleText) return null;

    return (
      <style
        // biome-ignore lint/security/noDangerouslySetInnerHTML: AntD 提取的样式是可信的 CSS 文本
        dangerouslySetInnerHTML={{ __html: styleText }}
      />
    );
  });

  return <StyleProvider cache={cache}>{children}</StyleProvider>;
}
