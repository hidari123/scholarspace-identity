/**
 * 认证页的「切换链接」。
 *
 * ======================================================================
 * 为什么不用 `<Button type="link">`
 * ======================================================================
 *
 * ** 设计系统里 `type="link"` 的按钮是有底色和边框的 **——
 *   ** `.ss-btn-text` 给的是「浅底 + 1px 边框 + 次级字色」**（** 三级色阶之一 **）。
 *
 * ** 但「去注册」「去登录」这类切换入口不是按钮 **——
 *   ** 它是「一句话里的一小段链接」**，
 *   ** 用按钮的壳装它，视觉上会跟真正的主按钮抢层级 **。
 *
 * ** 所以单独做一个组件 **——
 *   ** 5 处切换入口都用它 **，
 *   ** 长得一模一样 **。
 *
 * ======================================================================
 * 交互
 * ======================================================================
 *
 * ** 用 `<button type="button">` 而不是 `<a>` **——
 *   ** 切换是「换当前视图」**，** 不是「跳到另一个地址」**，
 *   ** 交给宿主决定怎么切 **（** 有的站要改路由，** 有的站要改状态 **）。
 */

'use client';
import type { ReactNode } from 'react';

export interface AuthSwitchLinkProps {
  /** 链接文字。 */
  children: ReactNode;
  /** 点击回调 —— ** 宿主决定怎么切 **。 */
  onClick: () => void;
  /** 额外的类名。 */
  className?: string | undefined;
}

/**
 * 认证页的「切换链接」。
 *
 * @param props the component props
 * @returns the link markup
 */
export function AuthSwitchLink({ children, onClick, className }: AuthSwitchLinkProps) {
  return (
    <button
      type="button"
      className={[
        'id-switch-link',
        'cursor-pointer border-none bg-none p-0 text-[13px] font-medium',
        'text-[var(--color-text-link)]',
        className ?? '',
      ]
        .filter(Boolean)
        .join(' ')}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
