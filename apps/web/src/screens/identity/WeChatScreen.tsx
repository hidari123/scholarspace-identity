'use client';

/**
 * 微信扫码登录页的交互部分。
 *
 * ======================================================================
 * 为什么拆成「服务端页面 + client 屏幕组件」
 * ======================================================================
 *
 * ** 路由文件（`app/<route>/page.tsx`）是服务端组件 **，
 *   ** 只负责「挂上去」**；** 交互全在本文件（client 组件）里 **。
 *
 * ** 这样做的好处 **——
 * - ** 路由层是服务端组件 **，** 静态预渲染直接产出完整 HTML **；
 * - ** 交互层是 client 组件 **，** 浏览器里才跑 **；
 * - ** 两层可以各自单独测试 **。
 */

import { WeChatQrCode } from '@scholarspace/identity-ui';
import { AuthFooter, AuthPage, SiteBrand } from '@scholarspace/ui';
import { useCallback } from 'react';

import { api, loadWeChatSdk } from '../../api';

/**
 * 微信扫码登录页。
 *
 * @returns the wechat page markup
 */
export function WeChatScreen() {
  // ⚠️ **取微信授权信息** ——
  //   authorizeUrl 和 state 都来自后端
  //   （state 必须服务端生成并签名，防 CSRF）。
  const handleFetchAuthorize = useCallback(async () => {
    const info = await api.fetchWeChatAuthorize();
    if (!info) {
      throw new Error('failed to fetch wechat authorize info');
    }
    return info;
  }, []);

  // ⚠️ **扫码成功** ——
  //   微信会把浏览器重定向到 redirect_uri，
  //   所以这里通常是「页面跳转」，不是函数内直接 resolve。
  const handleSuccess = useCallback((code: string, state: string) => {
    window.location.href = `/api/v1/auth/wechat/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`;
  }, []);

  return (
    <AuthPage brand={<SiteBrand />} footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}>
      <WeChatQrCode
        onFetchAuthorize={handleFetchAuthorize}
        loadSdk={loadWeChatSdk}
        onSuccess={handleSuccess}
      />
    </AuthPage>
  );
}
