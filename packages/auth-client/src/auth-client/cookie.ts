/**
 * 会话 Cookie —— ** 跨站会话的「载体」**。
 *
 * ======================================================================
 * Cookie 属性为什么是这样
 * ======================================================================
 *
 * | 属性 | 值 | 防什么 |
 * |---|---|---|
 * | `httpOnly` | `true` | ** XSS 偷不走 **（** JS 读不到 **）|
 * | `sameSite` | `lax` | ** CSRF **（** 第三方回调是 GET，** lax 允许 **）|
 * | `secure` | 生产开 | ** 明文传输 **|
 * | `path` | `/` | ** 所有路径都能拿到 ** |
 *
 * ** ⚠️ `path=/` 特别重要 **——
 * ** identity 的所有路径都要能拿到自己的 cookie **，
 * ** 不然「登录状态」就丢了 **。
 *
 * ======================================================================
 * ⚠️ 为什么 `domain` 不设
 * ======================================================================
 *
 * ** 各站独立域名 **——
 * ** ** 设了 `domain` 就成了「共享 cookie 域」**，
 * ** ** 一个站被 XSS 了，所有站沦陷 **。
 *
 * ** ⇒ 而且「独立部署」意味着各站可能不在同一个父域下 **——
 * ** ⇒ 设了 `domain` 反而可能不生效 **。
 */

export interface CookieOptions {
  /** Cookie 的名字。 */
  readonly name: string;
  /** Cookie 的值。 */
  readonly value: string;
  /** 有效期（** 秒 **）—— ** 不给就是「会话 cookie」**（** 关浏览器就没了 **）。 */
  readonly maxAge?: number | undefined;
  /** 是否只在 HTTPS 下发 —— ** 生产必须开 **。 */
  readonly secure?: boolean | undefined;
  /** 路径 —— ** 默认 `/` **。 */
  readonly path?: string | undefined;
}

/**
 * 拼一个 `Set-Cookie` 字符串。
 *
 * ** ⚠️ 手动拼而不是用框架的 API **——
 * ** ** 各站的框架不一样 **（** Next.js / FastAPI / 别的 **）**，
 * ** ** 但 `Set-Cookie` 的格式是标准 **。
 *
 * @param options 参数
 * @returns `Set-Cookie` 的值
 */
export function buildSessionCookie(options: CookieOptions): string {
  const parts = [
    `${options.name}=${encodeURIComponent(options.value)}`,
    `Path=${options.path ?? '/'}`,
    'HttpOnly',
    'SameSite=Lax',
  ];

  if (options.maxAge !== undefined) {
    parts.push(`Max-Age=${options.maxAge}`);
  }

  if (options.secure) {
    parts.push('Secure');
  }

  return parts.join('; ');
}

/**
 * 拼一个「删除 Cookie」的 `Set-Cookie`。
 *
 * ** ⚠️ 必须跟建的时候**同一个 path 和 name **——
 * ** ** 不然删不掉 **。
 *
 * @param options 参数
 * @returns `Set-Cookie` 的值
 */
export function buildClearSessionCookie(options: {
  readonly name: string;
  readonly path?: string | undefined;
  readonly secure?: boolean | undefined;
}): string {
  return buildSessionCookie({
    name: options.name,
    value: '',
    maxAge: 0,
    secure: options.secure,
    path: options.path ?? '/',
  });
}

/**
 * 从 Cookie 头里取一个值。
 *
 * @param header `Cookie` 头的值
 * @param name 要取的 cookie 名
 * @returns 值；没有返回 `null`
 */
export function readCookie(header: string | null | undefined, name: string): string | null {
  if (!header) return null;

  for (const part of header.split(';')) {
    const index = part.indexOf('=');
    if (index === -1) continue;

    const key = part.slice(0, index).trim();
    if (key !== name) continue;

    return decodeURIComponent(part.slice(index + 1).trim());
  }

  return null;
}
