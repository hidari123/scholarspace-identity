/**
 * 认证面板 —— 登录 / 注册 / 扫码 / 找回密码 的统一骨架。
 *
 * ======================================================================
 * 为什么要有这个组件
 * ======================================================================
 *
 * ** 各站的登录页必须长得一样 **——
 *   用户在论文站登录过一次，切到编排站又看到一个不一样的登录框，
 *   就会觉得「这俩不是一家」。
 *
 * ** 这跟「各站页面长得一样」是同一个要求 **——
 *   ** 所以壳放在这里（`identity-ui`）**，** 不放在每个站里 **。
 *   ** 其他站直接依赖 `@scholarspace/identity-ui` 就能拿到一模一样的登录页 **。
 *
 * ======================================================================
 * 面板里有什么
 * ======================================================================
 *
 * ```
 * 标题（欢迎回来）
 * 副标题（登录以继续你的研究工作）
 * 主体（各表单自己填）
 * 第三方登录分隔线
 * 底部切换（还没有账号？创建账号）
 * 法律条款（服务条款 / 隐私政策）
 * ```
 *
 * ** 面板本身不画边框 **——
 *   ** `AuthPage`（`@scholarspace/ui`）已经提供了卡片 **，
 *   ** 这里只管「卡片里的内容结构」**。
 */

'use client';
import { Divider, Typography } from '@scholarspace/ui';
import type { ReactNode } from 'react';

export interface AuthPanelProps {
  /** 标题。 */
  title: ReactNode;
  /** 副标题 —— ** 说明这一步在干什么 **。 */
  description?: ReactNode | undefined;
  /** 主体。 */
  children: ReactNode;
  /** 底部切换（去注册 / 去登录 / 返回）。 */
  footer?: ReactNode | undefined;
  /** 法律条款 —— ** 永远在最下面 **。 */
  legal?: ReactNode | undefined;
  /** 第三方登录分隔线文案 —— ** 给了才画分隔线 **。 */
  dividerText?: ReactNode | undefined;
  className?: string | undefined;
}

/**
 * 认证面板。
 *
 * @param props the component props
 * @returns the panel markup
 */
export function AuthPanel({
  title,
  description,
  children,
  footer,
  legal,
  dividerText,
  className,
}: AuthPanelProps) {
  return (
    <div className={['flex w-full flex-col', className ?? ''].filter(Boolean).join(' ')}>
      {/* 标题 */}
      <Typography.Title level={3} className="!mb-1.5 !text-xl !font-bold">
        {title}
      </Typography.Title>

      {/* 副标题 */}
      {description ? (
        <Typography.Paragraph className="ss-text-tertiary !mb-5 !text-[13px]">
          {description}
        </Typography.Paragraph>
      ) : null}

      {/* 主体 */}
      <div className="flex flex-col">{children}</div>

      {/* 第三方登录分隔线 */}
      {dividerText ? <Divider className="!my-5 !text-xs">{dividerText}</Divider> : null}

      {/* 底部切换 */}
      {footer ? (
        <div className="mt-5 border-t border-[var(--color-border-subtle)] pt-4 text-center text-[13px] text-[var(--color-text-tertiary)]">
          {footer}
        </div>
      ) : null}

      {/* 法律条款 —— 永远在最下面，字号最小但必须可见 */}
      {legal ? (
        <div className="mt-4 text-center text-[11px] leading-relaxed text-[var(--color-text-quaternary)]">
          {legal}
        </div>
      ) : null}
    </div>
  );
}
