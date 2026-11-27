'use client';

/**
 * 微信扫码登录页。
 *
 * ⚠️ **为什么是 client 组件** ——
 *   微信 SDK 只能在浏览器加载。
 *
 * ⚠️ **SDK 由宿主注入** ——
 *   不同环境（主站 / 独立站 / 移动端）加载方式不同，
 *   所以组件只接受一个 `loadSdk` 回调。
 */

import { WeChatQrCode } from '@scholarspace/identity-ui';
import { AuthPage, SiteBrand } from '@scholarspace/ui';
import { useCallback } from 'react';

import { api, loadWeChatSdk } from '../../src/api';

export default function WeChatPage() {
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
  //   所以这里是「页面跳转」，不是函数内 resolve。
  const handleSuccess = useCallback((code: string, state: string) => {
    window.location.href = `/api/v1/auth/wechat/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`;
  }, []);

  return (
    <AuthPage brand={<SiteBrand />} footer={<span>© 2026 ScholarSpace</span>}>
      <WeChatQrCode
        onFetchAuthorize={handleFetchAuthorize}
        loadSdk={loadWeChatSdk}
        onSuccess={handleSuccess}
      />
    </AuthPage>
  );
}
