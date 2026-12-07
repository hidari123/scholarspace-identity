/* *
 * 账号列表 —— ** 「管账号」**。
 *
 * ** 浏览器 → 这里 → identity **。
 */

import { proxyToIdentity } from '@/core/admin-proxy';

/**
 * GET `/api/admin/users`。
 *
 * @param request 请求
 * @returns 响应
 */
export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const limit = searchParams.get('limit') ?? '50';
  const offset = searchParams.get('offset') ?? '0';

  return proxyToIdentity(`/api/v1/admin/users?limit=${limit}&offset=${offset}`);
}
