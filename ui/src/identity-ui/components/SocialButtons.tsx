/**
 * 第三方 / 通行密钥 登录按钮组。
 *
 * ======================================================================
 * 为什么竖排全宽
 * ======================================================================
 *
 * - ** 移动端横排放不下 **——** 4 个按钮 + 图标至少要 480px **；
 * - ** 竖排每个按钮都是大靶子 **——** 移动端点击目标 ≥44px **；
 * - ** 图标 + 文案在一行 **——** 比纯文字更容易扫读 **。
 *
 * ======================================================================
 * 顺序不是随便排的
 * ======================================================================
 *
 * ```
 * 1. 通行密钥  —— 抗钓鱼，WebAuthn L3 是 W3C 标准
 * 2. 微信扫码  —— 中国区的主路径
 * 3. Google    —— 学术圈用 Google 账号的多
 * 4. GitHub    —— 开发者圈用 GitHub 的多
 * ```
 *
 * ** 通行密钥排第一 **——
 *   ** 它是最安全的方式 **，
 *   ** 但只有已经登记过的用户能用 **，
 *   ** 所以它在上面而不是「唯一入口」**。
 */

'use client';
import { Button } from '@scholarspace/ui';
import type { ReactNode } from 'react';

/**
 * 按钮类型 —— ** 只允许我们的包装层支持的那些 **。
 *
 * ⚠️ ** 我们的 `Button` 的 `variant` 不是 AntD 的 `variant` **——
 *   ** AntD 有 `outlined` / `dashed` / `solid` / `filled` **，
 *   ** 我们收窄成了 `primary` / `default` / `text` / `danger` / `danger-solid` / `link` **。
 */
type SocialButtonVariant = 'primary' | 'default' | 'text' | 'link';

export interface SocialButtonItem {
  /** 唯一 key。 */
  key: string;
  /** 显示文案。 */
  label: string;
  /** 点击回调。 */
  onClick?: (() => void) | undefined;
  /** 图标 —— ** 放在文字前面 **。 */
  icon?: ReactNode | undefined;
  /** 按钮类型 —— ** 默认 `default`（描边）**。 */
  variant?: SocialButtonVariant | undefined;
  /** 禁用。 */
  disabled?: boolean | undefined;
}

export interface SocialButtonsProps {
  /** 按钮列表 —— ** 顺序由调用方决定 **。 */
  items: SocialButtonItem[];
  className?: string | undefined;
}

/**
 * 第三方 / 通行密钥 登录按钮组。
 *
 * @param props the component props
 * @returns the button group markup
 */
export function SocialButtons({ items, className }: SocialButtonsProps) {
  if (items.length === 0) return null;

  return (
    <div className={['flex flex-col gap-2', className ?? ''].filter(Boolean).join(' ')}>
      {items.map((item) => (
        <Button
          key={item.key}
          //  ** 全宽 **——** 竖排大靶子 **。
          block
          variant={item.variant ?? 'default'}
          disabled={item.disabled ?? false}
          onClick={item.onClick}
          //  ** 图标 + 文案在同一行 **——
          //   ** AntD 的 Button 会给 icon 加间距 **。
          icon={item.icon}
        >
          {item.label}
        </Button>
      ))}
    </div>
  );
}
