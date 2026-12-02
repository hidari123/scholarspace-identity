/* *
 * 找回密码页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `ForgotPasswordScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `ForgotPasswordScreen.tsx` 里的说明 **。
 */

import { ForgotPasswordScreen } from '../../../src/screens/identity/ForgotPasswordScreen';

export default function Page() {
  return <ForgotPasswordScreen />;
}
