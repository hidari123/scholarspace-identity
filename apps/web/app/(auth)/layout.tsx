'use client';

/**
 * 认证站的壳。
 *
 * ======================================================================
 * 为什么必须是 client 组件
 * ======================================================================
 *
 * ** 主仓的 `(shell)/layout.tsx` 挂的是 `AppShell`（client 组件）**——
 *   ** 根布局的 `children` 因此是一个「client 边界之外的 slot」**。
 *
 * ** 关键效果 **——
 *   ** 根布局里那些用了 hook 的 Provider（`Providers` / `AntDStyleProvider`）**，
 *   ** 会被 Next 「内联」进服务端的 SSR 图 **，
 *   ** 在 SSR 阶段跑 hook —— React 的 dispatcher 是有的 **，
 *   ** 所以不会炸 **。
 *
 * ** 如果没有这一层 **——
 *   ** `Providers` 会变成 client reference **，
 *   ** 服务端渲染阶段不会执行它 **，
 *   ** 但它的兄弟节点 `AntDStyleProvider` 会在服务端被调用 **，
 *   ** `useMemo` 拿到 null dispatcher —— `next build` 直接崩 **：
 * ```
 * TypeError: Cannot read properties of null (reading 'useMemo')
 * ```
 */

import type { ReactNode } from 'react';

export interface AuthShellProps {
  children?: ReactNode;
}

/**
 * 认证站的壳。
 *
 * @param props the component props
 * @returns the shell markup
 */
export default function AuthShell({ children }: AuthShellProps) {
  return <>{children}</>;
}
