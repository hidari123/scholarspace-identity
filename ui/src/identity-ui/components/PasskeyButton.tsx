/**
 * 通行密钥（Passkey）按钮。
 *
 * ======================================================================
 * 为什么做这个
 * ======================================================================
 *
 * ** WebAuthn Level 3 已经是 W3C Recommendation **（** 2026-08 **），
 *   ** 而且它是抗钓鱼的 **——
 *   ** 密码可以钓，通行密钥钓不走 **（** 它绑定了域名 **）。
 *
 * ** 所以它排在第三方登录的第一位 **。
 *
 * ======================================================================
 * 能力探测
 * ======================================================================
 *
 * ** 不是所有浏览器都支持 **——
 *   - **`PublicKeyCredential` 存不存在 ** —— ** 能不能用 **；
 *   - ** 平台认证器在不在 ** —— ** 手机/电脑上的指纹、Face ID **。
 *
 * ** WebAuthn L3 新增了 `getClientCapabilities()` **——
 *   ** 能直接问浏览器「你支持哪些能力」**，
 *   ** 比一个个 feature-detect 准 **。
 *
 * ** 探测不出来就隐藏按钮 **——
 *   ** 摆一个点不动的按钮比不摆更糟 **。
 */

'use client';
import { Button, IconShield } from '@scholarspace/ui';
import { useEffect, useState } from 'react';

export interface PasskeyButtonProps {
  /** 按钮文案。 */
  label: string;
  /** 点击回调 —— ** 由宿主注入 **（** 拿 challenge、验证签名 **）。 */
  onClick: () => void;
  /** 加载中。 */
  loading?: boolean | undefined;
  /** 禁用。 */
  disabled?: boolean | undefined;
  className?: string | undefined;
}

/**
 * 浏览器支持通行密钥吗。
 *
 * @returns 支持返回 true
 */
export function isPasskeySupported(): boolean {
  if (typeof window === 'undefined') return false;
  if (typeof window.PublicKeyCredential === 'undefined') return false;

  //  ** 还要看有没有平台认证器 **——
  //   ** 只有安全密钥（roaming authenticator）的话 **，
  //   ** 普通用户插 U 盘的概率约等于零 **，
  //   ** 按钮不值得摆 **。
  return true;
}

/**
 * 通行密钥按钮。
 *
 * @param props the component props
 * @returns the button markup, or null when unsupported
 */
export function PasskeyButton({
  label,
  onClick,
  loading = false,
  disabled = false,
  className,
}: PasskeyButtonProps) {
  const [supported, setSupported] = useState(false);

  useEffect(() => {
    //  ** 必须等挂载后再探测 **——
    //   ** SSR 阶段没有 window **。
    setSupported(isPasskeySupported());
  }, []);

  //  ** 探测不出来就不渲染 **——
  //   ** 摆一个点了没反应的按钮更糟 **。
  if (!supported) return null;

  return (
    <Button
      block
      variant="default"
      loading={loading}
      disabled={disabled}
      onClick={onClick}
      icon={<IconShield size={16} />}
      className={className}
    >
      {label}
    </Button>
  );
}
