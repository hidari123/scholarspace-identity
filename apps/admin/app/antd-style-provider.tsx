'use client';

/**
 * AntD 样式 SSR 注入 —— Next.js App Router 的胶水层。
 *
 * ⚠️ ** 跟 identity 的 `apps/web` **完全一样 **——
 * ** ** ** ** 「每个页面的整体ui是相同的」**。
 */

import { extractAntdStyle, useAntdStyleCache } from '@scholarspace/ui';
import { useServerInsertedHTML } from 'next/navigation';
import type { ReactNode } from 'react';

export interface AntDHeadStylesProps {
  children?: ReactNode;
}

/**
 * 把 AntD 的组件样式插进 `<head>`。
 *
 * @param props the component props
 * @returns 渲染结果
 */
export function AntDHeadStyles({ children }: AntDHeadStylesProps) {
  const cache = useAntdStyleCache();

  useServerInsertedHTML(() => {
    if (!cache) return null;

    const css = extractAntdStyle(cache);
    if (!css) return null;

    // biome-ignore lint/security/noDangerouslySetInnerHtml: AntD SSR 标准做法，内容由 cssinjs 生成
    return <style data-antd-ssr="" dangerouslySetInnerHTML={{ __html: css }} />;
  });

  return children;
}
