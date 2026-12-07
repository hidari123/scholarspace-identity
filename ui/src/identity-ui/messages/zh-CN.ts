/**
 * 登录注册文案 —— 简体中文（L1，100% 覆盖）。
 *
 * key 规范：<domain>.<section>.<element>[.<state>]
 * 规范来源：packages/conventions/i18n/key-patterns.json
 *
 * ⚠️ 所有语言的 key 集合必须**完全一致** ——
 *    占位符也要一致（`{count}` 在每种语言都要有）。
 *    `packages/ui` 的 `findPlaceholderMismatches()` 会校验。
 */

export const zhCN = {
  // ── 入口 ────────────────────────────────────────────
  'identity.title.signIn': '登录',
  'identity.title.signUp': '注册',
  'identity.subtitle.signIn': '登录以继续使用学术工作空间',
  'identity.subtitle.signUp': '创建账号，开始你的学术旅程',
  'identity.tab.signIn': '登录',
  'identity.tab.signUp': '注册',

  // ── 表单 ────────────────────────────────────────────
  'identity.field.email': '邮箱',
  'identity.field.emailPlaceholder': 'name@example.com',
  'identity.field.password': '密码',
  'identity.field.passwordPlaceholder': '至少 12 位',
  'identity.field.phone': '手机号',
  'identity.field.phonePlaceholder': '13800138000',
  'identity.field.code': '验证码',
  'identity.field.codePlaceholder': '6 位数字',
  'identity.field.displayName': '昵称',
  'identity.field.displayNamePlaceholder': '选填',

  // ── 动作 ────────────────────────────────────────────
  'identity.action.signIn': '登录',
  'identity.action.signUp': '注册',
  'identity.action.sendCode': '发送验证码',
  'identity.action.resendCode': '重新发送（{seconds} 秒）',
  'identity.action.wechat': '微信扫码登录',
  'identity.action.google': '使用 Google 登录',
  'identity.action.github': '使用 GitHub 登录',
  'identity.action.switchToSignUp': '没有账号？去注册',
  'identity.action.switchToSignIn': '已有账号？去登录',
  'identity.action.back': '返回',

  // ── 第三方登录分隔 ──────────────────────────────────
  'identity.divider.or': '或',

  // ── 状态 ────────────────────────────────────────────

  'identity.state.submitting': '正在提交，请稍候',
  'identity.state.sending': '发送中…',
  'identity.state.verifying': '验证中…',
  'identity.state.redirecting': '正在跳转…',

  // ── 错误 ────────────────────────────────────────────
  'identity.error.emailRequired': '请输入邮箱',
  'identity.error.emailInvalid': '邮箱格式不正确',
  'identity.error.emailTaken': '该邮箱已被注册',
  'identity.error.passwordRequired': '请输入密码',
  'identity.error.passwordTooShort': '密码至少 12 位',
  'identity.error.passwordNeedsNumber': '密码需包含数字',
  'identity.error.passwordNeedsLetter': '密码需包含字母',
  'identity.error.phoneRequired': '请输入手机号',
  'identity.error.phoneInvalid': '手机号格式不正确',
  'identity.error.codeRequired': '请输入验证码',
  'identity.error.codeInvalid': '验证码无效或已过期',
  'identity.error.credentialsInvalid': '邮箱或密码错误',
  'identity.error.accountSuspended': '账号已被停用，请联系管理员',
  'identity.error.network': '网络异常，请检查连接后重试',
  'identity.error.unknown': '发生未知错误',

  // ── 提示 ────────────────────────────────────────────
  'identity.hint.emailRequired': '我们需要验证邮箱',
  'identity.hint.emailRequiredDescription':
    '邮箱用于接收验证邮件与找回密码。部分登录方式（如微信）不提供邮箱，需要手动补充。',
  'identity.hint.codeSent': '验证码已发送至 {email}',
  'identity.hint.agreeToTerms': '注册即表示同意服务条款与隐私政策',
  'identity.action.passkey': '使用通行密钥',
  'identity.action.rememberMe': '在此设备上保持登录',
  'identity.action.forgotPassword': '忘记密码？',
  'identity.action.backToSignIn': '返回登录',
  'identity.action.verifyAndContinue': '验证并登录',
  'identity.action.switchVerifyMethod': '换个方式验证',
  'identity.action.resendCodeNow': '重新发送',
  'identity.action.sendResetLink': '发送重置链接',
  'identity.action.resetPassword': '重置密码',
  'identity.action.refreshQrCode': '刷新二维码',
  'identity.field.newPassword': '新密码',
  'identity.field.confirmPassword': '确认密码',
  'identity.strength.weak': '强度：太弱',
  'identity.strength.fair': '强度：一般',
  'identity.strength.strong': '强度：强',
  'identity.strength.veryStrong': '强度：很强',
  'identity.strength.hint': '建议使用密码短语 —— 越长越安全',
  'identity.error.passwordTooLong': '密码太长了',
  'identity.error.passwordTooCommon': '这个密码太常见，请换一个',
  'identity.error.passwordMismatch': '两次输入的密码不一致',
  'identity.error.resetLinkExpired': '重置链接已失效',
  'identity.hint.resetLinkSent': '若该邮箱已注册，重置链接已发出',
  'identity.hint.resetLinkSentHint': '链接有效期 30 分钟。没收到的话检查垃圾邮件。',
  'identity.hint.passwordResetDone': '密码已重置',
  'identity.hint.passwordResetDoneHint': '其他设备上的登录已全部退出。请用新密码重新登录。',
  'identity.hint.resetLinkExpiredHint': '请重新申请一个重置链接。',
  'identity.hint.resetInvalidatesSessions': '重置后，其他设备上的登录会被全部退出。',
  'identity.hint.qrExpired': '二维码已过期',
  'identity.hint.qrExpiresIn': '{seconds} 秒后失效',
  'identity.title.resetPassword': '重置密码',
  'identity.subtitle.resetPassword': '输入注册邮箱，我们会发一个重置链接',
  'identity.title.setNewPassword': '设置新密码',
  'identity.subtitle.setNewPassword': '选一个你记得住的密码',
  'identity.title.authError': '登录失败',
  'identity.subtitle.authError': '第三方授权没有完成，请重试',
  'identity.title.completeProfile': '完善资料',
  'identity.subtitle.completeProfile': '再补一个邮箱，就能开始用了',
  'identity.link.terms': '服务条款',
  'identity.link.privacy': '隐私政策',
  'identity.error.authFailed': '登录失败，请重试',
  'identity.error.invalidCredentials': '邮箱或密码不正确',
  'identity.error.userNotFound': '账号不存在',
  'identity.error.userDisabled': '账号已被停用',
  'identity.error.weakPassword': '密码太弱，请换个更长的',
  'identity.error.invalidEmail': '邮箱格式不正确',
  'identity.error.invalidCode': '验证码无效或已过期',
  'identity.error.rateLimited': '尝试次数过多，请稍后再试',

  'identity.error.invalidRequest': '请求参数不合法，请检查后重试',
  'identity.error.serverError': '服务出错了，请稍后再试',
  'identity.error.invalidState': '登录状态已失效，请重新发起',
  'identity.error.oauthFailed': '第三方授权失败，请重试',
  'identity.error.oauthNotConfigured': '这个登录方式还没配置，请先用邮箱登录',
  'identity.title.consent': '授权请求',
  'identity.subtitle.consent': '有一个应用想访问你的身份信息',
  'identity.action.consentAllow': '同意',
  'identity.action.consentDeny': '拒绝',
  'identity.consent.scopesTitle': '它将获得',
  'identity.consent.scope.profile': '你的基本资料（昵称、头像）',
  'identity.consent.scope.email': '你的邮箱地址',
  'identity.consent.scope.roles': '你的角色权限',
  'identity.error.consentFailed': '授权失败，请重试',
} as const;
