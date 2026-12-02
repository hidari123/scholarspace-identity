/* *
 * 重置密码页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `ResetPasswordScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `ResetPasswordScreen.tsx` 里的说明 **。
 */

import { ResetPasswordScreen } from '../../../src/screens/identity/ResetPasswordScreen';

export default function Page() {
  return <ResetPasswordScreen />;
}
