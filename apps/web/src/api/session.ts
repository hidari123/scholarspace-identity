/**
 * 会话 API —— ** identity 自己的登录态 **。
 *
 * ⚠️ **跟 `core/cross-site.ts` 的 `getCurrentUser` 不是一回事** ——
 *   · `core/cross-site.ts` —— ** 站侧会话 **（** 跨站换来的 **`scholarspace_site_session`**）；
 *   · ** 这里** —— ** identity 自己的会话 **（** `scholarspace_session`**）。
 *
 * ⚠️ **门户在 identity 站自己身上** ——
 *   ** 所以用的是 identity 侧的 cookie **。
 */

/** 后端基址。 */
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/** 当前登录的人。 */
export interface CurrentUser {
  user_id: string;
  email: string;
  display_name: string;
  email_verified: string;
}

/**
 * 取当前登录的人。
 *
 * @returns 用户信息；没登录返回 `null`
 */
export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  const response = await fetch(`${BASE}/api/v1/auth/session/me`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
    cache: 'no-store',
  });

  if (!response.ok) {
    return null;
  }

  return (await response.json()) as CurrentUser;
}

/**
 * 退出登录。
 *
 * ⚠️ **失败也要跳走** ——
 *   ** cookie 过期的话后端会返回 401 **，
 *   ** 那也得回登录页 **。
 */
export async function fetchLogout(): Promise<void> {
  try {
    await fetch(`${BASE}/api/v1/auth/sign-out`, {
      method: 'POST',
      credentials: 'include',
    });
  } catch {
    //  ⚠️ 忽略错误 —— 反正要跳走。
  }
}
