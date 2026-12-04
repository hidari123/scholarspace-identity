/**
 * 跨站认证的类型 —— **「一次登录，全站通行」**。
 *
 * ======================================================================
 * 这些类型是「跨端契约」
 * ======================================================================
 *
 * ** 后端 `packages/services/auth` 的响应体 **跟**这里一一对应 **——
 * ** 改了后端就要改这里，** 反之亦然 **。
 *
 * ======================================================================
 * 为什么换票在「服务端」做
 * ======================================================================
 *
 * ** `client_secret` 绝不能进浏览器 **——
 * ** ** 任何拿到 secret 的人都能冒名换票 **。
 *
 * ** ⇒ 所以这个包是给「站的服务端」用的 **——
 * ** ** Next.js 的服务端组件 / Route Handler **。
 */

/** 一个站的注册信息 —— ** 从环境变量读 **。 */
export interface SiteCredentials {
  /** 站的 client id —— ** 比如 `paper` **。 */
  readonly clientId: string;
  /** 站的 client secret —— ** ⚠️ 只在服务端用 **。 */
  readonly clientSecret: string;
  /** 回调地址 —— ** ⚠️ 必须跟注册时一模一样 **。 */
  readonly redirectUri: string;
}

/** 授权的结果 —— ** identity 发码时给的 **。 */
export interface AuthorizeResponse {
  /** 授权地址 —— ** 浏览器该去的地方 **。 */
  readonly authorizationUrl: string;
  /** 要不要先登录 —— ** true = identity 那边没登录态 **。 */
  readonly requiresLogin: boolean;
  /** 站自己生成的 state —— ** 原样带回，防 CSRF **。 */
  readonly state: string;
}

/** 换票的结果 —— **「这是谁」**。 */
export interface SessionGrant {
  /** 用户 id —— ** 各站用它做「本地会话」的主体 **。 */
  readonly userId: string;
  /** 昵称。 */
  readonly displayName: string;
  /** 邮箱。 */
  readonly email: string;
  /** 角色列表。 */
  readonly roles: readonly string[];
  /** 授权码还能用多久（秒）。 */
  readonly expiresIn: number;
}

/** 后端的错误响应 —— ** 统一是 `{code, message}` **。 */
export interface ErrorBody {
  /** 错误码 —— ** 跨端契约 **。 */
  readonly code: string;
  /** 错误描述。 */
  readonly message: string;
}

/**
 * 跨站认证的错误。
 *
 * ** ⚠️ 带上 `code` **——
 * ** ** 前端按 `code` 映射 i18n key **，
 * ** ** 不知道 code 就没法显示对的提示 **。
 */
export class AuthClientError extends Error {
  /** 错误码。 */
  readonly code: string;
  /** HTTP 状态码。 */
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message || code);
    this.name = 'AuthClientError';
    this.code = code;
    this.status = status;
  }
}
