/**
 * 认证流程用到的图标。
 *
 * ======================================================================
 * 为什么用 AntD 的图标，** 而不是 `packages/ui` 的自研图标集 **
 * ======================================================================
 *
 * ** `packages/ui` 的图标是「自研线性图标」**——
 *   ** 统一的 1.75 描边、24×24 viewBox、跟随 currentColor **。
 *
 * ** 但第三方登录按钮上的图标是「品牌 logo」**——
 * ```
 * 微信   ●●● 两个气泡（填充）
 * Google G 字标（填充 + 品牌色）
 * GitHub 猫（填充）
 * ```
 *
 * ** 品牌 logo 没有「线性版本」**——
 *   ** 硬画成线性会走形 **，
 *   ** 而 AntD 的 `@ant-design/icons` 里本来就有这几个品牌图标 **。
 *
 * ** 所以分工是 **：
 * - ** 界面图标 **（** 设置、搜索、箭头、警告……**）—— ** 走 `packages/ui` **；
 * - ** 品牌 logo **（** 微信、Google、GitHub **）—— ** 走 AntD **；
 * - ** 认证语义图标 **（** 通行密钥、邮箱、手机、密码 **）—— ** 也走 AntD **，
 *   ** 因为它们是「标准符号」**，
 *   ** 跟 AntD 的 `Input` / `Form` 视觉语言更搭 **。
 */

'use client';

import {
  GithubOutlined,
  GoogleOutlined,
  KeyOutlined,
  LockOutlined,
  MailOutlined,
  PhoneOutlined,
  SafetyCertificateOutlined,
  WechatOutlined,
} from '@ant-design/icons';
import type { ReactNode } from 'react';

/** 品牌 / 语义图标的名字。 */
export type AuthIconName =
  | 'wechat'
  | 'google'
  | 'github'
  | 'passkey'
  | 'mail'
  | 'phone'
  | 'lock'
  | 'shield';

/**
 * 品牌色的官方值。
 *
 * ** 为什么 Google 也要染蓝 **——
 *   ** AntD 的 `GoogleOutlined` 是单色的 **，
 *   ** 官方 logo 是四色 G **。
 *   ** 染成品牌蓝已经比纯黑好认了 **。
 */
export const AUTH_BRAND_COLORS = {
  wechat: '#07C160',
  google: '#4285F4',
  github: '#24292F',
} as const;

/**
 * 图标表 —— ** 名字 → 图标 **。
 *
 * @param name 图标名
 * @param size 尺寸（px）
 * @param color 颜色 —— ** 不给就用「这个图标该有的颜色」**
 * @returns 图标节点
 */
export function authIcon(name: AuthIconName, size = 16, color?: string): ReactNode {
  //  ** 品牌图标自带品牌色 **——
  //   ** 微信是绿的、Google 是蓝的、GitHub 是黑的 **，
  //   ** 这是它们「一眼能认出来」的关键 **。
  const brandColor = AUTH_BRAND_COLORS[name as keyof typeof AUTH_BRAND_COLORS];

  //  ** 非品牌图标用 AntD 的次要文字色 **——
  //   ** 这是 AntD `Input` 的 `prefix` 用的颜色 **，
  //   ** 不给的话会继承输入框的文字色（** 深色 **），
  //   ** 看着就「不像 AntD 的图标」**。
  const resolved = color ?? brandColor ?? 'var(--ant-color-text-tertiary)';

  const props = {
    style: {
      fontSize: size,
      color: resolved,
    },
  };

  switch (name) {
    case 'wechat':
      return <WechatOutlined {...props} />;
    case 'google':
      return <GoogleOutlined {...props} />;
    case 'github':
      return <GithubOutlined {...props} />;
    case 'passkey':
      return <KeyOutlined {...props} />;
    case 'mail':
      return <MailOutlined {...props} />;
    case 'phone':
      return <PhoneOutlined {...props} />;
    case 'lock':
      return <LockOutlined {...props} />;
    case 'shield':
      return <SafetyCertificateOutlined {...props} />;
    default:
      return null;
  }
}
