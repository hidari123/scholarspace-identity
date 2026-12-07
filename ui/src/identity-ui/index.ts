/**
 * @scholarspace/identity-ui —— 登录注册前端组件。
 *
 * ⚠️ 本包是**可复用组件包**：
 *   · 不绑死后端地址与协议（API 由宿主注入）
 *   · 不绑定微信 SDK 的加载方式（由宿主注入）
 *   · 12 种界面语言，与 `@scholarspace/ui` 的 i18n 机制一致
 */

'use client';

/**
 * ⚠️ ** 这个 barrel 只导出「client 组件」 **——
 *   ** 纯数据（文案表）和纯函数（校验规则）不能从这里导出 **。
 *
 * ** 原因 **——
 *   ** Next.js 的 RSC 分析里，** `'use client'` 的模块 **，
 *   ** 它的所有导出都会变成「client reference」 **，
 *   ** 服务端就不能直接调用了 **。
 *
 * ** 所以：**
 * - ** 文案表 ** —— 走 `@scholarspace/identity-ui/messages`；
 * - ** 校验函数 ** —— 走 `@scholarspace/identity-ui/validation`。
 */
export { AuthPanel, type AuthPanelProps } from './components/AuthPanel';
export { AuthSwitchLink, type AuthSwitchLinkProps } from './components/AuthSwitchLink';
export { ConsentForm, type ConsentFormProps } from './components/ConsentForm';
export { ForgotPasswordForm, type ForgotPasswordFormProps } from './components/ForgotPasswordForm';
export { MfaChallengeForm, type MfaChallengeFormProps } from './components/MfaChallengeForm';
export { OtpInput, type OtpInputProps } from './components/OtpInput';
export { OtpVerifyForm, type OtpVerifyFormProps } from './components/OtpVerifyForm';
export {
  isPasskeySupported,
  PasskeyButton,
  type PasskeyButtonProps,
} from './components/PasskeyButton';
export {
  computePasswordStrength,
  PasswordStrength,
  type PasswordStrengthLevel,
  type PasswordStrengthProps,
} from './components/PasswordStrength';
export { ResetPasswordForm, type ResetPasswordFormProps } from './components/ResetPasswordForm';
export { SignInForm, type SignInFormProps } from './components/SignInForm';
export { SignUpForm, type SignUpFormProps } from './components/SignUpForm';
export {
  type SocialButtonItem,
  SocialButtons,
  type SocialButtonsProps,
} from './components/SocialButtons';
export { WeChatQrCode, type WeChatQrCodeProps } from './components/WeChatQrCode';
