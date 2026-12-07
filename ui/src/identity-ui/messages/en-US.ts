/**
 * 登录注册文案 —— 英文（L1，100% 覆盖）。
 *
 * ⚠️ key 集合与占位符必须与 zh-CN **完全一致**。
 */

export const enUS = {
  // ── Entry ──────────────────────────────────────────
  'identity.title.signIn': 'Sign in',
  'identity.title.signUp': 'Sign up',
  'identity.subtitle.signIn': 'Sign in to continue with your academic workspace',
  'identity.subtitle.signUp': 'Create an account to start your academic journey',
  'identity.tab.signIn': 'Sign in',
  'identity.tab.signUp': 'Sign up',

  // ── Fields ─────────────────────────────────────────
  'identity.field.email': 'Email',
  'identity.field.emailPlaceholder': 'name@example.com',
  'identity.field.password': 'Password',
  'identity.field.passwordPlaceholder': 'At least 12 characters',
  'identity.field.phone': 'Phone number',
  'identity.field.phonePlaceholder': '13800138000',
  'identity.field.code': 'Verification code',
  'identity.field.codePlaceholder': '6 digits',
  'identity.field.displayName': 'Display name',
  'identity.field.displayNamePlaceholder': 'Optional',

  // ── Actions ────────────────────────────────────────
  'identity.action.signIn': 'Sign in',
  'identity.action.signUp': 'Sign up',
  'identity.action.sendCode': 'Send code',
  'identity.action.resendCode': 'Resend in {seconds}s',
  'identity.action.wechat': 'Sign in with WeChat',
  'identity.action.google': 'Sign in with Google',
  'identity.action.github': 'Sign in with GitHub',
  'identity.action.switchToSignUp': 'No account? Sign up',
  'identity.action.switchToSignIn': 'Have an account? Sign in',
  'identity.action.back': 'Back',

  // ── Divider ────────────────────────────────────────
  'identity.divider.or': 'or',

  // ── States ─────────────────────────────────────────

  'identity.state.submitting': 'Submitting, please wait…',
  'identity.state.sending': 'Sending…',
  'identity.state.verifying': 'Verifying…',
  'identity.state.redirecting': 'Redirecting…',

  // ── Errors ─────────────────────────────────────────
  'identity.error.emailRequired': 'Email is required',
  'identity.error.emailInvalid': 'Invalid email address',
  'identity.error.emailTaken': 'This email is already registered',
  'identity.error.passwordRequired': 'Password is required',
  'identity.error.passwordTooShort': 'Password must be at least 12 characters',
  'identity.error.passwordNeedsNumber': 'Password must contain a number',
  'identity.error.passwordNeedsLetter': 'Password must contain a letter',
  'identity.error.phoneRequired': 'Phone number is required',
  'identity.error.phoneInvalid': 'Invalid phone number',
  'identity.error.codeRequired': 'Verification code is required',
  'identity.error.codeInvalid': 'Invalid or expired verification code',
  'identity.error.credentialsInvalid': 'Incorrect email or password',
  'identity.error.accountSuspended': 'This account is suspended. Please contact an administrator.',
  'identity.error.network': 'Network error. Check your connection and try again.',
  'identity.error.unknown': 'Something went wrong',

  // ── Hints ──────────────────────────────────────────
  'identity.hint.emailRequired': 'We need to verify your email',
  'identity.hint.emailRequiredDescription':
    'Your email is used for verification and password recovery. Some sign-in methods (such as WeChat) do not provide an email, so you will need to add one manually.',
  'identity.hint.codeSent': 'Verification code sent to {email}',
  'identity.hint.agreeToTerms':
    'By signing up you agree to the Terms of Service and Privacy Policy',
  'identity.action.passkey': 'Use a passkey',
  'identity.action.rememberMe': 'Keep me signed in on this device',
  'identity.action.forgotPassword': 'Forgot password?',
  'identity.action.backToSignIn': 'Back to sign in',
  'identity.action.verifyAndContinue': 'Verify and sign in',
  'identity.action.switchVerifyMethod': 'Use a different method',
  'identity.action.resendCodeNow': 'Resend',
  'identity.action.sendResetLink': 'Send reset link',
  'identity.action.resetPassword': 'Reset password',
  'identity.action.refreshQrCode': 'Refresh QR code',
  'identity.field.newPassword': 'New password',
  'identity.field.confirmPassword': 'Confirm password',
  'identity.strength.weak': 'Strength: weak',
  'identity.strength.fair': 'Strength: fair',
  'identity.strength.strong': 'Strength: strong',
  'identity.strength.veryStrong': 'Strength: very strong',
  'identity.strength.hint': 'Use a passphrase — the longer, the safer',
  'identity.error.passwordTooLong': 'Password is too long',
  'identity.error.passwordTooCommon': 'This password is too common. Please choose another.',
  'identity.error.passwordMismatch': 'The passwords do not match',
  'identity.error.resetLinkExpired': 'This reset link has expired',
  'identity.hint.resetLinkSent': 'If that email is registered, a reset link has been sent',
  'identity.hint.resetLinkSentHint':
    'The link is valid for 30 minutes. Check your spam folder if you do not see it.',
  'identity.hint.passwordResetDone': 'Password reset',
  'identity.hint.passwordResetDoneHint':
    'All other devices have been signed out. Sign in again with your new password.',
  'identity.hint.resetLinkExpiredHint': 'Please request a new reset link.',
  'identity.hint.resetInvalidatesSessions':
    'Resetting your password signs you out on all other devices.',
  'identity.hint.qrExpired': 'The QR code has expired',
  'identity.hint.qrExpiresIn': 'Expires in {seconds}s',
  'identity.title.resetPassword': 'Reset password',
  'identity.subtitle.resetPassword': 'Enter your email and we will send a reset link',
  'identity.title.setNewPassword': 'Set a new password',
  'identity.subtitle.setNewPassword': 'Choose a password you will remember',
  'identity.title.authError': 'Sign-in failed',
  'identity.subtitle.authError': 'Third-party authorization did not complete. Please try again.',
  'identity.title.completeProfile': 'Complete your profile',
  'identity.subtitle.completeProfile': 'Add one email address to get started',
  'identity.link.terms': 'Terms of Service',
  'identity.link.privacy': 'Privacy Policy',
  'identity.error.authFailed': 'Sign-in failed. Please try again.',
  'identity.error.invalidCredentials': 'Incorrect email or password',
  'identity.error.userNotFound': 'Account not found',
  'identity.error.userDisabled': 'This account is disabled',
  'identity.error.weakPassword': 'Password is too weak. Please choose a longer one.',
  'identity.error.invalidEmail': 'Invalid email address',
  'identity.error.invalidCode': 'Invalid or expired verification code',
  'identity.error.rateLimited': 'Too many attempts. Please try again later.',

  'identity.error.invalidRequest': 'Invalid request. Please check and try again.',
  'identity.error.serverError': 'Something went wrong on our side. Please try again later.',
  'identity.error.invalidState': 'Your sign-in request expired. Please start over.',
  'identity.error.oauthFailed': 'Third-party authorization failed. Please try again.',
  'identity.error.oauthNotConfigured':
    'This sign-in method is not configured yet — use email for now',
  'identity.title.consent': 'Authorization request',
  'identity.subtitle.consent': 'An app wants to access your identity',
  'identity.action.consentAllow': 'Allow',
  'identity.action.consentDeny': 'Deny',
  'identity.consent.scopesTitle': 'It will get',
  'identity.consent.scope.profile': 'Your basic profile (display name, avatar)',
  'identity.consent.scope.email': 'Your email address',
  'identity.consent.scope.roles': 'Your role permissions',
  'identity.error.consentFailed': 'Authorization failed, please try again',
} as const;
