/* *
 * 授权错误页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `AuthErrorScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `AuthErrorScreen.tsx` 里的说明 **。
 */

import { AuthErrorScreen } from '../../../../src/screens/identity/AuthErrorScreen';

export default function Page() {
  return <AuthErrorScreen />;
}
