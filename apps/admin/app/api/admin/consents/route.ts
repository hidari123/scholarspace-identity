/* *
 * 同意记录 —— ** 「查同意记录」**。
 *
 * ** 浏览器 → 这里 → identity **。
 */

import { proxyToIdentity } from '@/core/admin-proxy';

/**
 * GET `/api/admin/consents`。
 *
 * @param request 请求
 * @returns 响应
 */
export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const userId = searchParams.get('user_id') ?? '';
  const limit = searchParams.get('limit') ?? '50';
  const offset = searchParams.get('offset') ?? '0';

  const query = new URLSearchParams({ limit, offset });
  if (userId) {
    query.set('user_id', userId);
  }

  return proxyToIdentity(`/api/v1/admin/consents?${query.toString()}`);
}
