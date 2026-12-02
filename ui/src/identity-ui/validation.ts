/**
 * 表单校验 —— 纯函数，无 React 依赖。
 *
 * ⚠️ **为什么单独抽出来**：
 *   校验规则是业务逻辑，放进组件里就没法单独测。
 *   纯函数 + 独立测试 = 规则可验证。
 *
 * ⚠️ **规则与后端一致**：
 *   `identity-core` 的 `EmailAddress` / `PhoneNumber` 值对象与
 *   `identity-providers` 的密码强度检查是同一套规则。
 *   前端校验只是为了**即时反馈**，不能替代后端校验。
 */

/** 校验结果。 */
export interface ValidationResult {
  /** 是否通过。 */
  valid: boolean;
  /** 失败时的 i18n key（`identity.error.*`）。 */
  errorKey?: string;
}

/** 邮箱格式正则 —— 与后端 `identity_core.entities` 的规则一致。 */
const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

/** 中国大陆手机号 —— 与后端一致。 */
const PHONE_PATTERN = /^1[3-9]\d{9}$/;

/* *
 * ======================================================================
 * 密码规则 —— 对齐 NIST SP 800-63B / OWASP
 * ======================================================================
 *
 * ** 为什么改 **——
 *   ** 原来的规则是「≥10 位 + 至少一个数字 + 至少一个字母」**，
 *   ** 那是 2016 年的思路 **。
 *
 * ** NIST SP 800-63B 的说法 **：
 * - ** 长度是主要因素 **，** 不是字符组成 **；
 * - ** 不要强制「必须含大小写 + 数字 + 符号」**——
 *   ** 那条规则把人推向 `Password1!` 这种可预测的密码 **；
 * - ** 用「长度 + 常见密码黑名单」**；
 * - ** 最短长度要按是否开 MFA 分档 **：
 *   - ** 开了 MFA **：≥8；
 *   - ** 没开 MFA **：≥15。
 *
 * ** 我们默认开 MFA **，** 但取 12 而不是 8 **——
 *   ** 8 位太短，** 12 位是「够长又不烦人」的平衡点 **。
 *
 * ⚠️ ** 前后端必须同时改 **——
 *   ** 后端 `identity-providers` 的 `_validate_strength` 是同一套规则 **，
 *   ** 只改前端会出现「前端过了后端不过」**。
 *
 * ** 最长长度 128 ** —— ** 允许密码短语 **，
 *   ** 也避免超长密码拖垮 bcrypt **。
 */

/** 密码最小长度 —— 与后端 `identity-providers` 一致。 */
export const MIN_PASSWORD_LENGTH = 12;

/** 密码最大长度 —— ** 至少 64，允许密码短语 **。 */
export const MAX_PASSWORD_LENGTH = 128;

/**
 * 常见密码黑名单 —— ** 前端快速反馈 **。
 *
 * ⚠️ ** 只是「明显不行」的那几个 **——
 *   ** 完整的泄露库判断在后端 **（** 后端可以查 Pwned Passwords **）。
 */
const COMMON_PASSWORDS = new Set([
  'password',
  'password1',
  'passw0rd',
  '123456',
  '12345678',
  '123456789',
  '1234567890',
  'qwerty',
  'qwertyuiop',
  'abc123',
  '111111',
  '123123',
  'admin',
  'admin123',
  'administrator',
  'letmein',
  'welcome',
  'monkey',
  'dragon',
  'iloveyou',
  'sunshine',
  'princess',
  'football',
  'baseball',
  'superman',
  'trustno1',
  'starwars',
  'master',
  'shadow',
  'qazwsx',
  'zxcvbn',
  'asdfgh',
  'asdfghjkl',
  'test',
  'test123',
  'guest',
  'login',
  'scholarspace',
]);

/** 校验邮箱。 */
export function validateEmail(email: string): ValidationResult {
  const trimmed = email.trim();
  if (!trimmed) return { valid: false, errorKey: 'identity.error.emailRequired' };
  if (!EMAIL_PATTERN.test(trimmed)) {
    return { valid: false, errorKey: 'identity.error.emailInvalid' };
  }
  return { valid: true };
}

/** 校验手机号。 */
export function validatePhone(phone: string): ValidationResult {
  const trimmed = phone.trim();
  if (!trimmed) return { valid: false, errorKey: 'identity.error.phoneRequired' };
  if (!PHONE_PATTERN.test(trimmed)) {
    return { valid: false, errorKey: 'identity.error.phoneInvalid' };
  }
  return { valid: true };
}

/**
 * 密码里是否含常见密码。
 *
 * ======================================================================
 * 规则有多细，为什么
 * ======================================================================
 *
 * ** 目标 **：** 挡住 `passwordpassword` / `123456123456` 这种 **，
 *   ** 但不能误伤 `Str0ngPassword!` 这种正常密码 **。
 *
 * ** 判定条件（两个都要满足）**：
 * 1. ** 常见词长度 ≥ 6 ** —— ** 短词（`test`）出现在正常密码里太常见 **，
 *    ** 误报会让人放弃这个功能 **；
 * 2. ** 常见词占了密码的 ≥ 40% **——
 *    ** `passwordpassword` 里 "password" 占 50% **，** 挡住 **；
 *    ** `Str0ngPassword!` 里只占 50%**……** 但它大小写混着 **。
 *
 * ** 所以还要加一条 **：** 必须是全小写的常见词 **——
 *   ** `password` 匹配 **，`Str0ngPassword` 不匹配 **（因为原串是大写 P **）。
 *   ** 这正好符合实际 **：** 攻击者字典里全是小写 **。
 *
 * @param password 密码明文
 * @returns 含常见密码返回 true
 */
export function containsCommonPassword(password: string): boolean {
  for (const common of COMMON_PASSWORDS) {
    if (common.length < 6) continue;

    //  ** 常见词本身必须原样出现（小写）**——
    //   ** `Str0ngPassword!` 里的 "Password" 大写 P，** 不匹配 **。
    if (!password.includes(common)) continue;

    //  ** 占的比例够大才判弱 **。
    const occurrences = password.split(common).length - 1;
    const covered = occurrences * common.length;
    if (covered / password.length >= 0.4) return true;
  }
  return false;
}

/**
 * 校验密码强度。
 *
 * ⚠️ 规则与后端 `EmailPasswordProvider._validate_strength` 一致：
 *   **长度 ≥ 12 且 ≤ 128，且不是常见密码 **。
 *
 * ⚠️ **不再要求「必须含数字 + 字母」**——
 *   ** NIST SP 800-63B 明确反对字符组成规则 **：
 *   ** 那些规则把人推向 `Password1!` 这种可预测的密码 **。
 *
 * ⚠️ **按优先级只报一个错** —— 同时报「太短」和「太常见」会让用户不知道先改哪个。
 */
export function validatePassword(password: string): ValidationResult {
  if (!password) return { valid: false, errorKey: 'identity.error.passwordRequired' };
  if (password.length < MIN_PASSWORD_LENGTH) {
    return { valid: false, errorKey: 'identity.error.passwordTooShort' };
  }
  if (password.length > MAX_PASSWORD_LENGTH) {
    return { valid: false, errorKey: 'identity.error.passwordTooLong' };
  }
  //  ** 常见密码 **——
  //   ** `passwordpassword` 够长 **，** 但它还是弱密码 **，
  //   ** 所以要查「包含」而不只是「等于」**。
  if (containsCommonPassword(password)) {
    return { valid: false, errorKey: 'identity.error.passwordTooCommon' };
  }
  return { valid: true };
}

/** 校验验证码。 */
export function validateCode(code: string): ValidationResult {
  const trimmed = code.trim();
  if (!trimmed) return { valid: false, errorKey: 'identity.error.codeRequired' };
  return { valid: true };
}

/** 登录方式。 */
export type SignInMethod = 'email' | 'wechat' | 'google' | 'github' | 'sms';

/** 表单值。 */
export interface SignInFormValues {
  email?: string;
  password?: string;
  phone?: string;
  code?: string;
  displayName?: string;
}

/**
 * 校验整个登录表单。
 *
 * ⚠️ **按方式分别校验** —— 邮箱登录要邮箱+密码，
 *   短信登录要手机号+验证码，第三方登录什么都不用填。
 *
 * @param method 登录方式
 * @param values 表单值
 */
export function validateSignInForm(
  method: SignInMethod,
  values: SignInFormValues,
): ValidationResult {
  if (method === 'email') {
    const email = validateEmail(values.email ?? '');
    if (!email.valid) return email;

    return validatePassword(values.password ?? '');
  }

  if (method === 'sms') {
    const phone = validatePhone(values.phone ?? '');
    if (!phone.valid) return phone;

    return validateCode(values.code ?? '');
  }

  // 第三方登录 —— 前端不校验，交给 provider
  return { valid: true };
}

/**
 * 校验注册表单。
 *
 * ⚠️ 注册比登录多一项：确认密码。
 */
export function validateSignUpForm(
  method: SignInMethod,
  values: SignInFormValues & { confirmPassword?: string },
): ValidationResult {
  const base = validateSignInForm(method, values);
  if (!base.valid) return base;

  if (method === 'email') {
    if (values.confirmPassword !== values.password) {
      // ⚠️ 没有专门的 key —— 复用密码错误 key 避免文案膨胀
      return { valid: false, errorKey: 'identity.error.credentialsInvalid' };
    }
  }

  return { valid: true };
}
