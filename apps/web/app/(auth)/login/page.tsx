/* *
 * 登录页（服务端路由文件）。
 *
 * ⚠️ ** 路由文件保持服务端组件 **——
 *   ** 交互逻辑都在 `SignInScreen`（client 组件）里 **。
 *
 * ** 这样拆的好处 **——
 * - ** 路由层是服务端组件 **，** 静态预渲染直接产出 HTML **；
 * - ** 交互层是 client 组件 **，** 浏览器里才跑 **；
 * - ** 两边都能被单独测试 **。
 */

import { SignInScreen } from '../../../src/screens/identity/SignInScreen';

export default function Page() {
  return <SignInScreen />;
}
