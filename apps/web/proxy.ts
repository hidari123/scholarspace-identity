/**
 * 登录守卫 —— **「一次登录，全站通行」的入口**。
 *
 * ======================================================================
 * 它干什么
 * ======================================================================
 *
 * ```
 * 用户访问一个要登录的页面
 *    ↓
 * 本站有会话吗？
 *    ├─ 有 → 放行
 *    └─ 没 → 302 到 identity 申请过站票
 *             ↓
 *          identity 有会话吗？
 *             ├─ 有 → 发码 → 跳回本站 → 本页重跑 → 放行
 *             └─ 没 → identity 显示登录页
 * ```
 *
 * **⇒ 用户只登一次，** 之后各站都直接过 **。
 *
 * ======================================================================
 * ⚠️ 为什么是 middleware 而不是每个页面自己判断
 * ======================================================================
 *
 * ** 每个页面自己判断 **——
 * ** ** 忘了就漏 **，** 而且要写 N 遍 **。
 *
 * ** ⇒ middleware 一处拦 **——
 * ** ** 漏不掉 **。
 *
 * ======================================================================
 * ⚠️ 它只能看「有没有 cookie」，不能看「cookie 有效吗」
 * ======================================================================
 *
 * ** middleware 在 Edge Runtime 跑 **——
 * ** ** 它连不上本站的后端 **。
 *
 * ** ⇒ 所以这里只做「有没有 cookie」的粗筛 **——
 * ** ** 真正的校验在页面上用 `getCurrentUser()` 做 **。
 *
 * ** ⚠️ 代价 **——
 * ** ** 拿着一个过期的 cookie 会先进来 **，
 * ** ** 然后在页面上被弹出去 **。
 * ** ** 这可以接受 **——
 ** ** 不会漏放行 **。
 */

import { resolveConfig } from '@scholarspace/auth-client';
import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

/** 本站自己的会话 cookie 名。 */
const SESSION_COOKIE_NAME = 'scholarspace_site_session';

/**
 * 需要登录的路径前缀。
 *
 * ⚠️ **只列真正要登录的页面** ——
 * ** 登录页、注册页这些**不能**拦，
 * ** 不然会「无限跳转」**。
 */
const PROTECTED_PREFIXES = ['/account', '/settings', '/library', '/papers'];

/**
 * ⚠️ ** 地址从统一配置来 **——
 *   ** ** 解析规则**跟前端**完全一致 **。
 *
 * ⚠️ ** 叫 `appConfig` **——
 *   ** ** 下面**已经有一个 `config` **（** 站点的静态配置 **），
 *   ** ** ** 重名会**互相覆盖** **。
 */
const appConfig = resolveConfig(process.env);

/** identity 服务的地址。 */
const IDENTITY_URL = appConfig.identityUrl;

/** 本站自己的 client id。 */
const CLIENT_ID = appConfig.siteClientId;

/** 本站的回调地址。 */
const REDIRECT_URI = process.env.SITE_REDIRECT_URI ?? '/auth/callback';

/**
 * 登录守卫（** Next 16 的 `proxy` 约定 **）。
 *
 * @param request HTTP 请求
 * @returns 放行，或者重定向到 identity
 */
export function proxy(request: NextRequest): NextResponse {
  const { pathname } = request.nextUrl;

  //  ** 不用登录的页面 **——** 直接放行 **。
  const needsLogin = PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
  if (!needsLogin) {
    return NextResponse.next();
  }

  //  ** 有 cookie **——** 放行 **。
  //  ** ⚠️ 这里只做「粗筛」**——
  //  ** ** 真正的校验在页面上 **（** middleware 连不上后端 **）。
  if (request.cookies.get(SESSION_COOKIE_NAME)?.value) {
    return NextResponse.next();
  }

  //  ** 没 cookie **——** 跳 identity 申请过站票 **。
  const origin = request.nextUrl.origin;
  const redirectUri = REDIRECT_URI.startsWith('http') ? REDIRECT_URI : `${origin}${REDIRECT_URI}`;

  const params = new URLSearchParams({
    client_id: CLIENT_ID,
    redirect_uri: redirectUri,
    //  ** state 要能对上 **——
    //   ** ** 这里是「跳回本站的哪一页」**。
    state: encodeURIComponent(pathname),
  });

  const target = new URL(`${IDENTITY_URL}/api/v1/auth/session/authorize`);
  target.search = params.toString();

  return NextResponse.redirect(target);
}

/**
 * 哪些路径要过这个守卫。
 *
 * ⚠️ **排除静态资源 **——** 不然图片、CSS 都要跳转 **。
 */
export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)'],
};
