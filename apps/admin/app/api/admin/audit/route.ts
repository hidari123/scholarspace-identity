/* *
 * 安全事件 —— ** 「查审计」**。
 *
 * ** 浏览器 → 这里 → identity **。
 */

import { proxyToIdentity } from '@/core/admin-proxy';

/**
 * GET `/api/admin/audit`。
 *
 * @param request 请求
 * @returns 响应
 */
export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const eventType = searchParams.get('event_type') ?? '';
  const limit = searchParams.get('limit') ?? '50';
  const offset = searchParams.get('offset') ?? '0';

  const query = new URLSearchParams({ limit, offset });
  if (eventType) {
    query.set('event_type', eventType);
  }

  return proxyToIdentity(`/api/v1/admin/audit?${query.toString()}`);
}
