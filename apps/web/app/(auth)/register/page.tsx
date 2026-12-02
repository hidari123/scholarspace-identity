/* *
 * 注册页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `SignUpScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `SignUpScreen.tsx` 里的说明 **。
 */

import { SignUpScreen } from '../../../src/screens/identity/SignUpScreen';

export default function Page() {
  return <SignUpScreen />;
}
