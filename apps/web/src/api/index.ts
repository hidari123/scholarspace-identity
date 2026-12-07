/**
 * 认证 API 客户端。
 *
 * ⚠️ **为什么单独一个文件** ——
 *   页面组件只管交互，API 调用集中在这里，
 *   换后端协议时只改这一个文件。
 *
 * ⚠️ **错误返回 i18n key 而不是原文** ——
 *   `SignInForm` 的约定是「返回错误码（i18n key）」，
 *   所以这里不返回后端的错误文本，
 *   而是把后端的 error code 映射成本站的 key。
 */

/**
 * ⚠️ ** 类型要从「纯类型模块」导入 **——
 *   ** 不能从 client 组件的 barrel 导入 **，
 *   ** 否则服务端拿到的会变成 client reference **。
 */
import type { SignInFormValues, SignInMethod } from '@scholarspace/identity-ui/validation';

/**
 * 后端基址。
 *
 * ⚠️ **默认指向 identity 仓的 `identity-http` 服务（8002）** ——
 *   **「你是谁」的服务在 identity 仓 **，
 *   ** 组装仓的 `auth` 服务只管「你能做什么」**（** 角色 / 停用 / 审计 **）。
 *
 * ⚠️ **端点路径跟迁移前完全一致 **——
 *   ** `/api/v1/auth/sign-in` / `sign-up` / `email-code` / `password-reset` **……
 *   ** ** 所以前端代码一行都不用改 **。
 */
/** 待处理的 MFA 挑战 —— ** 登录时后端要二次验证就会带上 **。 */
let pendingMfaChallenge: string | null = null;

/** 这个用户开了哪些二次验证方式 —— ** 跟挑战一起带回来 **。 */
let pendingMfaMethods: string[] = [];

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/**
 * 把后端的错误码映射成本站的 i18n key。
 *
 * ⚠️ **为什么要映射** ——
 *   后端说 "invalid_credentials"，用户看不懂；
 *   前端要显示「邮箱或密码不正确」。
 *
 * @param code - 后端返回的 error code
 * @returns 对应的 i18n key
 */
function toMessageKey(code: string): string {
  const known: Record<string, string> = {
    invalid_credentials: 'identity.error.invalidCredentials',
    user_disabled: 'identity.error.userDisabled',
    user_not_found: 'identity.error.userNotFound',
    email_taken: 'identity.error.emailTaken',
    weak_password: 'identity.error.weakPassword',
    invalid_email: 'identity.error.invalidEmail',
    invalid_code: 'identity.error.invalidCode',
    rate_limited: 'identity.error.rateLimited',
    server_error: 'identity.error.serverError',
    //  ** 请求参数不合法 **——
    //   ** 后端的 422（** Pydantic 校验失败 **）** 统一成这个 code **，
    //   ** ** 没有它的话所有校验错误都显示成「服务出错了」 **，
    //   ** ** 真正的错误被掩盖 **。
    invalid_request: 'identity.error.invalidRequest',
    //  ** 密码策略（后端 `PasswordPolicyError` 的 code）** ——
    password_too_short: 'identity.error.passwordTooShort',
    password_too_long: 'identity.error.passwordTooLong',
    password_too_common: 'identity.error.passwordTooCommon',
    //  ** 第三方授权 **——
    oauth_failed: 'identity.error.oauthFailed',
    invalid_state: 'identity.error.invalidState',
    unknown_provider: 'identity.error.oauthNotConfigured',
    provider_not_configured: 'identity.error.oauthNotConfigured',
  };

  return known[code] ?? 'identity.error.unknown';
}

/**
 * 解析错误响应。
 *
 * @param response - fetch 的响应
 * @returns i18n key
 */
async function readError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => ({}))) as {
    code?: string;
    message?: string;
    detail?: { code?: string } | unknown[];
  };

  //  ** 兼容三种形状 **——
  //   ** ① `{code, message}` **—— ** 后端的标准错误体 **；
  //   ** ② `{detail: {code}}` **—— ** FastAPI 的 HTTPException 形状 **；
  //   ** ③ `{detail: [...]}` **—— ** ⚠️ FastAPI 的校验错误数组 **。
  //
  //  ** ⚠️ 第三种必须单独认 **——
  //   ** 它是**数组**，** 里面没有 `code` **，
  //   ** ** 不认它的话会退化成 `server_error` **，
  //   ** ** 用户看到「服务出错了」**，
  //   ** ** 真正的错误（**「多了个 method 字段」**）被完全掩盖 **。
  if (Array.isArray(body.detail)) {
    return toMessageKey('invalid_request');
  }

  const detailCode =
    typeof body.detail === 'object' && body.detail !== null && 'code' in body.detail
      ? (body.detail as { code?: string }).code
      : undefined;

  const code = body.code ?? detailCode ?? 'server_error';
  return toMessageKey(code);
}

/** 微信授权信息。 */
export interface WeChatAuthorize {
  /** 微信授权页地址。 */
  authorizeUrl: string;
  /** 防 CSRF 的 state（后端生成并签名）。 */
  state: string;
}

/**
 * 加载微信官方 SDK。
 *
 * ⚠️ **SDK 是脚本注入** ——
 *   微信没有 npm 包，只能动态插 `<script>`。
 *   重复调用会复用同一个 promise（避免插多个标签）。
 */
let sdkPromise: Promise<void> | null = null;

/**
 * 加载微信 JS-SDK。
 *
 * @returns 加载完成的 promise
 */
export function loadWeChatSdk(): Promise<void> {
  if (sdkPromise) return sdkPromise;

  sdkPromise = new Promise<void>((resolve, reject) => {
    // ⚠️ **已经加载过了** ——
    if (typeof window !== 'undefined' && window.wx) {
      resolve();
      return;
    }

    const script = document.createElement('script');
    script.src = 'https://res.wx.qq.com/open/js/jweixin-1.6.0.js';
    script.async = true;

    script.onload = () => resolve();
    script.onerror = () => {
      sdkPromise = null;
      reject(new Error('failed to load wechat sdk'));
    };

    document.head.appendChild(script);
  });

  return sdkPromise;
}

/** 认证 API。 */
export const api = {
  /**
   * 登录。
   *
   * ⚠️ **⚠️ 字段要显式列出来** ——
   *   ** 不能用 `{ method, ...values }` 展开 **——
   *   ** ** 后端 `SignInRequest` 是 `extra="forbid"` **，
   *   ** ** 多发一个字段就是 422 **。
   *
   *   ** ⚠️ 真实踩过的坑 **——
   *   ** 之前用 `...values` 展开，**
   *   ** ** 表单一加 `confirmPassword` 就注册 422 **，
   *   ** ** 而且 422 的错误体没有 `code`，**
   *   ** ** 前端只能显示「服务出错了」**，
   *   ** ** 真正的错误被掩盖了 **。
   *
   * @param method 登录方式（email / phone）
   * @param values 表单值
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async signIn(method: SignInMethod, values: SignInFormValues): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/sign-in`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          method: method === 'sms' ? 'phone' : 'email',
          email: values.email ?? '',
          phone: values.phone ?? '',
          password: values.password ?? '',
          remember: true,
        }),
      });

      if (!response.ok) {
        return readError(response);
      }

      //  ⚠️ ⚠️ ⚠️ 后端要 MFA **——
      //   ** ** 响应里带 `mfa_challenge` **，
      //   ** ** 而且**没有会话 cookie** **。
      const body = (await response.json().catch(() => ({}))) as {
        mfa_challenge?: string;
        mfa_methods?: string[];
      };
      pendingMfaChallenge = body.mfa_challenge ?? null;
      pendingMfaMethods = body.mfa_methods ?? [];

      return undefined;
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 取「待处理的 MFA 挑战」。
   *
   * ⚠️ ** 为什么存在模块级变量里 **——
   *   ** ** 登录响应带回来的 **，
   *   ** ** 页面拿到后要**再走一次 MFA** **，
   *   ** ** 两次调用之间没地方放 **。
   *
   * @returns 挑战；没有返回 `undefined`
   */
  takePendingMfaChallenge(): string | undefined {
    const challenge = pendingMfaChallenge;
    pendingMfaChallenge = null;
    return challenge ?? undefined;
  },

    /**
     * 取「这个用户开了哪些二次验证方式」。
     *
     * ⚠️ ** 为什么也放在模块级变量里 **——
     *   ** ** MFA 闸门**没发 cookie** **，
     *   ** ** **没法用会话去问 `/mfa/methods`** **。
     *   ** ** 所以后端**在登录响应里一起带回来**。
     *
     * @returns 方式列表
     */
    takePendingMfaMethods(): string[] {
      const methods = pendingMfaMethods;
      pendingMfaMethods = [];
      return methods;
    },

  /**
   * 注册。
   *
   * ⚠️ **⚠️ 字段要显式列出来** ——
   *   ** 不能用 `{ method, ...values }` 展开 **——
   *   ** ** 后端 `SignUpRequest` 是 `extra="forbid"` **，
   *   ** ** 多发 `method` / `confirmPassword` / `displayName` 都是 422 **。
   *
   *   ** ⚠️ 注意 `displayName` → `display_name` **——
   *   ** ** 后端是 snake_case **，
   *   ** ** 前端表单是 camelCase **，** 边界上要转 **。
   *
   * @param method 注册方式
   * @param values 表单值
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async signUp(method: SignInMethod, values: SignInFormValues): Promise<string | undefined> {
    //  ** 注册只走邮箱 **——
    //   ** 后端的 `SignUpRequest` 没有 `method` 字段 **，
    //   ** ** 发了就是 422 **（** `extra="forbid"` **）。
    //  ** ** 第三方注册走的是 OAuth 回调，** 不走这个端点 **。
    void method;

    try {
      const response = await fetch(`${BASE}/api/v1/auth/sign-up`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          email: values.email ?? '',
          password: values.password ?? '',
          display_name: values.displayName ?? '',
          code: values.code ?? '',
        }),
      });

      return response.ok ? undefined : await readError(response);
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 发邮箱验证码。
   *
   * @param email - 邮箱
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async sendEmailCode(email: string): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/email-code`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      });

      return response.ok ? undefined : await readError(response);
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 发重置密码邮件。
   *
   * @param email - 邮箱
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async requestPasswordReset(email: string): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/password-reset`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      });

      return response.ok ? undefined : await readError(response);
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 用重置 token 设新密码。
   *
   * ⚠️ ** token 是一次性的 **——
   *   ** 后端用掉就失效 **，** 前端不管 **。
   *
   * @param token - 重置链接里的 token
   * @param password - 新密码
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async resetPassword(token: string, password: string): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/password-reset/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ token, password }),
      });

      return response.ok ? undefined : await readError(response);
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 取微信授权信息。
   *
   * @returns 授权地址和 state；失败返回 undefined
   */
  async fetchWeChatAuthorize(): Promise<WeChatAuthorize | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/wechat/authorize`, {
        credentials: 'include',
      });

      if (!response.ok) return undefined;

      const body = (await response.json()) as {
        authorize_url?: string;
        authorizeUrl?: string;
        state?: string;
      };
      //  ** 后端是 snake_case **（** 跟 admin 接口一致 **）
      const url = body.authorize_url ?? body.authorizeUrl;
      if (!url || !body.state) return undefined;

      return { authorizeUrl: url, state: body.state };
    } catch {
      return undefined;
    }
  },

  /**
   * 取第三方授权地址。
   *
   * ⚠️ **为什么先取再跳，而不是直接拼 URL 跳过去**——
   *   ** 直接拼的话，** 拿不到「为什么失败」的信息 **：
   *   ** 后端没起 → 浏览器直接报「无法访问此网站」**，
   *   ** 第三方没配 → 跳到一个不存在的域名 **，
   *   ** 用户看到的都是「网络错误」，** 什么线索都没有 **。
   *
   *   ** 先 fetch 一下 **，
   *   ** 成功就拿到带 state 的地址 **，
   *   ** 失败就返回错误码 **，** 前端显示成一条明确的提示 **。
   *
   * @param provider - 提供方（google / github / wechat）
   * @returns 授权地址；失败返回 i18n key
   */
  async fetchOAuthAuthorize(provider: 'google' | 'github' | 'wechat'): Promise<string | undefined> {
    const origin = typeof window === 'undefined' ? '' : window.location.origin;
    const redirect = `${origin}/oauth/${provider}`;

    try {
      const response = await fetch(
        `${BASE}/api/v1/auth/oauth/${provider}/authorize?redirect_uri=${encodeURIComponent(redirect)}`,
        { credentials: 'include' },
      );

      if (!response.ok) return await readError(response);

      const body = (await response.json()) as { authorize_url?: string; authorizeUrl?: string };
      //  ** 后端用的是 snake_case **（** 跟现有的 admin 接口一致 **），
      //   ** camelCase 也认一下 **，** 万一以后换实现 **。
      const url = body.authorize_url ?? body.authorizeUrl;
      if (!url) return 'identity.error.unknown';

      return url;
    } catch {
      return 'identity.error.network';
    }
  },
};
