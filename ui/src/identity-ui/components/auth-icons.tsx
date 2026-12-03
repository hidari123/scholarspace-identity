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
 * 图标表 —— ** 名字 → 图标 **。
 *
 * @param name 图标名
 * @param size 尺寸（px）
 * @returns 图标节点
 */
export function authIcon(name: AuthIconName, size = 16): ReactNode {
  const props = { style: { fontSize: size } };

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
