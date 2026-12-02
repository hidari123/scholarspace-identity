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

/** 后端基址。 */
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8001';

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
  const body = (await response.json().catch(() => ({}))) as { code?: string };
  return toMessageKey(body.code ?? 'server_error');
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
   * @param method - 登录方式（email / phone）
   * @param values - 表单值
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async signIn(method: SignInMethod, values: SignInFormValues): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/sign-in`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ method, ...values }),
      });

      return response.ok ? undefined : await readError(response);
    } catch {
      return 'identity.error.network';
    }
  },

  /**
   * 注册。
   *
   * @param method - 注册方式（email / phone）
   * @param values - 表单值
   * @returns 成功返回 undefined，失败返回 i18n key
   */
  async signUp(method: SignInMethod, values: SignInFormValues): Promise<string | undefined> {
    try {
      const response = await fetch(`${BASE}/api/v1/auth/sign-up`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ method, ...values }),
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

      const body = (await response.json()) as Partial<WeChatAuthorize>;
      if (!body.authorizeUrl || !body.state) return undefined;

      return { authorizeUrl: body.authorizeUrl, state: body.state };
    } catch {
      return undefined;
    }
  },

  /**
   * OAuth 授权地址。
   *
   * @param provider - 提供方（google / github）
   * @returns 授权地址
   */
  oauthUrl(provider: 'google' | 'github'): string {
    const origin = typeof window === 'undefined' ? '' : window.location.origin;
    const redirect = `${origin}/oauth/${provider}`;
    return `${BASE}/api/v1/auth/oauth/${provider}/authorize?redirect_uri=${encodeURIComponent(redirect)}`;
  },
};
