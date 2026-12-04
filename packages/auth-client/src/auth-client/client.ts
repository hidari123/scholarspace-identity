/**
 * 跨站认证客户端 —— **「一次登录，全站通行」**。
 *
 * ======================================================================
 * 这个包解决什么问题
 * ======================================================================
 *
 * ** 5 个站（paper / slides / orchestra / community / …）都需要同一套逻辑 **：
 * ```
 * ① 未登录 → 跳 identity 申请过站票
 * ② 回调   → 拿 code 换身份
 * ③ 换到   → 建「本站自己的会话」
 * ```
 *
 * ** ⇒ 如果每个站各写一遍，** 5 个站必然写出 5 种 **——
 * ** ** 安全漏洞、边界 case 都会漏 **。
 *
 * ** ⇒ 所以收进这个包 **——
 * ** ** 一处实现，** 5 个站共用 **。
 *
 * ======================================================================
 * ⚠️ 只在「服务端」用
 * ======================================================================
 *
 * ** `clientSecret` 绝不能进浏览器 **——
 * ** ** 任何拿到 secret 的人都能冒名换票 **。
 *
 * ** ⇒ 这个包**不要**在 `'use client'` 的组件里 import **。
 */

import {
  AuthClientError,
  type AuthorizeResponse,
  type ErrorBody,
  type SessionGrant,
  type SiteCredentials,
} from './types';

/**
 * 后端的原始响应 —— ** snake_case **。
 *
 * ** ⚠️ 跟 `SessionGrant`（** camelCase **）分开 **——
 * ** ** 转换只发生在这一处 **，
 * ** ** 其他地方都用 camelCase **。
 */
interface RawSessionGrant {
  readonly user_id: string;
  readonly display_name?: string | undefined;
  readonly email?: string | undefined;
  readonly roles?: readonly string[] | undefined;
  readonly expires_in?: number | undefined;
}

export interface AuthClientOptions {
  /** identity 服务的地址 —— ** 比如 `https://identity.scholarspace.com` **。 */
  readonly identityUrl: string;
  /** 这个站的注册信息。 */
  readonly site: SiteCredentials;
  /** fetch 实现 —— ** 默认用全局的 **。 */
  readonly fetchImpl?: typeof fetch | undefined;
}

/**
 * 跨站认证客户端。
 *
 * ** 用法 **——
 * ```ts
 * const client = new AuthClient({
 *   identityUrl: process.env.IDENTITY_URL!,
 *   site: {
 *     clientId: process.env.SITE_CLIENT_ID!,
 *     clientSecret: process.env.SITE_CLIENT_SECRET!,
 *     redirectUri: `${process.env.SITE_ORIGIN}/auth/callback`,
 *   },
 * });
 *
 * // ① 浏览器该去哪儿
 * const url = client.authorizeUrl({ state: 'abc' });
 *
 * // ② 回调时换票
 * const grant = await client.exchange({ code, state: 'abc' });
 * ```
 */
export class AuthClient {
  /** identity 服务的地址（** 去掉末尾斜杠 **）。 */
  private readonly identityUrl: string;
  /** 这个站的注册信息。 */
  private readonly site: SiteCredentials;
  /** fetch 实现。 */
  private readonly fetchImpl: typeof fetch;

  constructor(options: AuthClientOptions) {
    this.identityUrl = options.identityUrl.replace(/\/+$/, '');
    this.site = options.site;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch;
  }

  /**
   * 生成「浏览器该去哪儿」的地址。
   *
   * ** ⚠️ 浏览器直接跳过去 **——
   * ** ** identity 自己决定「发码」还是「先登录」**。
   *
   * @param state 站自己生成的 state（** 原样带回，防 CSRF **）
   * @returns 授权地址
   */
  authorizeUrl(state: string): string {
    const params = new URLSearchParams({
      client_id: this.site.clientId,
      redirect_uri: this.site.redirectUri,
      state,
    });
    return `${this.identityUrl}/api/v1/auth/session/authorize?${params.toString()}`;
  }

  /**
   * 拿授权码换身份。
   *
   * ** ⚠️ 这是一次性操作 **——
   * ** ** 同一个 code 换第二次会失败 **。
   *
   * @param params 换票参数
   * @returns 用户身份
   * @throws AuthClientError 后端返回了错误
   */
  async exchange(params: {
    readonly code: string;
    readonly state?: string;
  }): Promise<SessionGrant> {
    const response = await this.fetchImpl(`${this.identityUrl}/api/v1/auth/session/exchange`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code: params.code,
        client_id: this.site.clientId,
        client_secret: this.site.clientSecret,
        redirect_uri: this.site.redirectUri,
        state: params.state ?? '',
      }),
    });

    if (!response.ok) {
      throw await this.toError(response);
    }

    const body = (await response.json()) as RawSessionGrant;
    return {
      userId: body.user_id,
      displayName: body.display_name ?? '',
      email: body.email ?? '',
      roles: body.roles ?? [],
      expiresIn: body.expires_in ?? 0,
    };
  }

  /**
   * 申请一张过站票（** 给「服务端要自己跳转」的场景用 **）。
   *
   * ** ⚠️ 正常情况下浏览器直接跳 `authorizeUrl()` 就行 **——
   * ** ** 这个方法是给「服务端要知道 identity 有没有登录态」用的 **。
   *
   * @param state 站自己生成的 state
   * @returns 授权结果
   * @throws AuthClientError 后端返回了错误
   */
  async authorize(params: { readonly state: string }): Promise<AuthorizeResponse> {
    const query = new URLSearchParams({
      client_id: this.site.clientId,
      redirect_uri: this.site.redirectUri,
      state: params.state,
    });

    const response = await this.fetchImpl(
      `${this.identityUrl}/api/v1/auth/session/authorize?${query.toString()}`,
    );

    if (!response.ok) {
      throw await this.toError(response);
    }

    const body = (await response.json()) as {
      authorization_url: string;
      requires_login: boolean;
      state: string;
    };

    return {
      authorizationUrl: body.authorization_url,
      requiresLogin: body.requires_login ?? false,
      state: body.state ?? params.state,
    };
  }

  /**
   * 把失败响应变成 `AuthClientError`。
   *
   * ** ⚠️ 后端统一返回 `{code, message}` **——
   * ** ** 拿不到就退化成 `server_error` **。
   *
   * @param response 失败响应
   * @returns 错误
   */
  private async toError(response: Response): Promise<AuthClientError> {
    let code = 'server_error';
    let message = '';

    try {
      const body = (await response.json()) as Partial<ErrorBody>;
      code = body.code ?? code;
      message = body.message ?? '';
    } catch {
      //  ** 响应体不是 JSON **——
      //   ** 保持默认的 `server_error` **。
    }

    return new AuthClientError(code, message, response.status);
  }
}
