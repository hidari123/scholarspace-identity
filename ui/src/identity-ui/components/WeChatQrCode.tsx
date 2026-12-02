/**
 * 微信扫码登录 —— 二维码容器。
 *
 * ⚠️ 设计：**不自己生成二维码**。
 *
 *   微信开放平台要求用官方的 `WxLogin` JS SDK 渲染二维码 ——
 *   自己生成二维码会丢掉微信的会话绑定，扫码后回调拿不到 code。
 *
 *   所以本组件只负责：
 *     ① 向后端要授权 URL 与 state
 *     ② 加载微信官方 SDK
 *     ③ 在容器 div 上初始化
 *     ④ 轮询/接收回调
 *
 *   宿主负责注入 SDK 加载与回调处理 —— 这样本包不绑死微信 SDK 的加载方式。
 */

'use client';
import { Alert, Button, Spin, Typography, useTranslate } from '@scholarspace/ui';
import { useCallback, useEffect, useRef, useState } from 'react';

export interface WeChatQrCodeProps {
  /**
   * 获取微信授权信息。
   *
   * ⚠️ 返回的 `authorizeUrl` 与 `state` 来自**后端** ——
   * state 必须由服务端生成并签名（防 CSRF），前端不能自己造。
   */
  onFetchAuthorize: () => Promise<{ authorizeUrl: string; state: string }>;
  /**
   * 加载微信官方 SDK。
   *
   * ⚠️ 由宿主注入 —— 不同环境（主站 / 独立站 / 移动端）加载方式不同。
   */
  loadSdk: () => Promise<void>;
  /**
   * 扫码成功回调。
   *
   * ⚠️ 微信会把浏览器重定向到 redirect_uri ——
   *    所以这里通常是「页面跳转」，而不是函数内直接 resolve。
   */
  onSuccess?: (code: string, state: string) => void;
  /** 加载中。 */
  loading?: boolean;
  /**
   * 二维码有效期（秒）。
   *
   * ⚠️ ** 默认 180 秒（3 分钟）**——
   *   ** 微信官方的经验值 **。
   *   ** 超过就要提示用户「二维码已过期，点一下刷新」**。
   */
  expiresIn?: number;
  /** 二维码过期后重新获取。 */
  onRefresh?: (() => void) | undefined;
}

/** 微信 SDK 初始化所需的全局对象。 */
interface WxLoginConstructor {
  new (config: {
    appid: string;
    scope: string;
    redirect_uri: string;
    state: string;
    href: string;
    onload?: () => void;
    onerror?: (error: unknown) => void;
  }): {
    destroy: () => void;
  };
}

declare global {
  interface Window {
    WxLogin?: WxLoginConstructor;
  }
}

export function WeChatQrCode({
  onFetchAuthorize,
  loadSdk,
  onSuccess,
  loading = false,
  expiresIn = 180,
  onRefresh,
}: WeChatQrCodeProps) {
  const t = useTranslate();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const instanceRef = useRef<{ destroy: () => void } | null>(null);
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [ready, setReady] = useState(false);
  //  ** 剩余有效秒数 **—— ** 0 表示已过期 **。
  const [remaining, setRemaining] = useState(expiresIn);

  //  ** 倒计时 **。
  useEffect(() => {
    if (!ready || remaining <= 0) return;
    const timer = setTimeout(() => setRemaining(remaining - 1), 1000);
    return () => clearTimeout(timer);
  }, [ready, remaining]);

  const initQrCode = useCallback(async () => {
    setErrorKey(undefined);

    try {
      // ① 先拿授权信息 —— state 必须服务端生成
      setRemaining(expiresIn);
      const { authorizeUrl, state } = await onFetchAuthorize();

      // ② 加载微信官方 SDK
      await loadSdk();

      if (!window.WxLogin) {
        setErrorKey('identity.error.unknown');
        return;
      }

      // ③ 解析出 SDK 需要的参数
      const params = new URLSearchParams(authorizeUrl.split('?')[1] ?? '');
      const appid = params.get('appid') ?? '';
      const redirectUri = params.get('redirect_uri') ?? '';
      const scope = params.get('scope') ?? 'snsapi_login';

      // ④ 在容器上初始化
      if (!containerRef.current) return;

      instanceRef.current?.destroy();
      instanceRef.current = new window.WxLogin({
        appid,
        scope,
        redirect_uri: redirectUri,
        state,
        href: '',
        onload: () => setReady(true),
        onerror: () => setErrorKey('identity.error.unknown'),
      });

      // ⚠️ 微信 SDK 没有提供 code 回调 ——
      //    扫码成功后浏览器会跳到 redirect_uri，由那边解析 code + state。
      //    所以这里只把 state 留在 context 里供宿主使用。
      onSuccess?.('', state);
    } catch {
      setErrorKey('identity.error.network');
    }
  }, [expiresIn, onFetchAuthorize, loadSdk, onSuccess]);

  useEffect(() => {
    void initQrCode();

    return () => {
      instanceRef.current?.destroy();
      instanceRef.current = null;
    };
  }, [initQrCode]);

  //  ** 过期了 **——
  //   ** 二维码要盖住 **，
  //   ** 免得用户扫一个已经失效的码 **。
  const expired = ready && remaining <= 0;

  return (
    <div className="id-qr-container">
      {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

      {!ready && !errorKey ? (
        <div className="id-qr-loading">
          <Spin size="large" />
        </div>
      ) : null}

      {/* ⚠️ 微信 SDK 会往这个 div 里塞 iframe —— 不能用 React 接管它的子节点 */}
      <div ref={containerRef} />

      {/* 过期遮罩 */}
      {expired ? (
        <div className="id-qr-expired-mask">
          <Typography.Text type="secondary" className="id-text-sm">
            {t('identity.hint.qrExpired')}
          </Typography.Text>
          {onRefresh ? (
            <Button type="primary" onClick={onRefresh}>
              {t('identity.action.refreshQrCode')}
            </Button>
          ) : null}
        </div>
      ) : null}

      {/* 有效期倒计时 */}
      {ready && !expired ? (
        <div className="id-qr-hint">
          <Typography.Text type="secondary" className="id-text-xs">
            {t('identity.hint.qrExpiresIn', { seconds: remaining })}
          </Typography.Text>
        </div>
      ) : null}

      {loading ? (
        <div className="id-qr-loading-mask">
          <Spin className="id-qr-mask-spin" />
        </div>
      ) : null}
    </div>
  );
}
