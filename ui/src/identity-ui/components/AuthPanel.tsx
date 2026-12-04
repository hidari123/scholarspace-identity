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
import { Divider, LoadingOverlay, Typography } from '@scholarspace/ui';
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
  /**
   * ** ⚠️ 是否在提交中 **——
   *   ** ** true 时整个面板不能点 **。
   *
   * ** ⇒ 这就是「loading 时页面不能再点击」的实现 **——
   * ** ** 光靠按钮的 `loading` 只挡住那一个按钮 **，
   * ** ** 输入框、链接、第三方登录按钮都还能点 **。
   */
  busy?: boolean | undefined;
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
  busy = false,
  className,
}: AuthPanelProps) {
  return (
    <div className={['id-panel', className ?? ''].filter(Boolean).join(' ')}>
      {/* 标题 */}
      <Typography.Title level={3} className="id-panel-title">
        {title}
      </Typography.Title>

      {/* 副标题 */}
      {description ? (
        <Typography.Paragraph className="id-panel-description ss-text-tertiary">
          {description}
        </Typography.Paragraph>
      ) : null}

      {/*
       * ** ⚠️ 主体外面套遮罩 **——
       *   ** 提交中时整个面板不能点 **。
       *
       * ** ⇒ 用户的要求 **——
       *   ** 「点击按钮之后如果还在 loading，那么这个页面是不能再点击的」**。
       *
       * ** ⇒ 遮罩只盖「主体」**——
       *   ** ** 标题和副标题还是清楚的 **，
       *   ** ** 用户知道自己在哪 **。
       */}
      <LoadingOverlay busy={busy} label="正在提交，请稍候">
        {/* 主体 */}
        <div className="id-panel-body">{children}</div>

        {/* 第三方登录分隔线 */}
        {dividerText ? <Divider className="id-divider">{dividerText}</Divider> : null}
      </LoadingOverlay>

      {/* 底部切换 */}
      {footer ? <div className="id-panel-footer">{footer}</div> : null}

      {/* 法律条款 —— 永远在最下面，字号最小但必须可见 */}
      {legal ? <div className="id-panel-legal">{legal}</div> : null}
    </div>
  );
}
