'use client';

/**
 * 错误页 —— 某个页面渲染时抛错。
 *
 * ** 必须是 client 组件 **——
 *   ** Next 的 `error.tsx` 靠 `reset` 重新渲染 **，
 *   ** 而 `reset` 只有 client 才有 **。
 */

export { ErrorBoundaryPage as default } from '@scholarspace/ui';
