/* *
 * 微信扫码登录页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `WeChatScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `WeChatScreen.tsx` 里的说明 **。
 */

import { WeChatScreen } from '../../../src/screens/identity/WeChatScreen';

export default function Page() {
  return <WeChatScreen />;
}
