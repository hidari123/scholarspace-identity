/* *
 * 首次登录补资料页。
 *
 * ⚠️ **服务端组件** —— ** 交互都在 `OnboardingScreen.tsx` 里（client 组件）**。
 *
 * ⚠️ ** 客户端组件当页面会崩 `next build` **——
 *   ** 见 `OnboardingScreen.tsx` 里的说明 **。
 */

import { OnboardingScreen } from '../../../src/screens/identity/OnboardingScreen';

export default function Page() {
  return <OnboardingScreen />;
}
