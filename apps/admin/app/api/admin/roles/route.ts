/* *
 * 角色 —— ** 「管角色」**。
 *
 * ======================================================================
 * ⚠️ 为什么角色不跟另外三块在一起
 * ======================================================================
 *
 * ** ADR-0017 的分工 **：
 * - ** `identity`（独立仓）** = **「你是谁」** —— ** ** 这里的三块 **；
 * - ** `auth`（组装仓）** = **「你能做什么」** —— ** ** 角色**在那 **。
 *
 * ** ⇒ ** ** 角色**走**另一个服务 **，
 * ** ** * * ** 但**签名机制一样 **——
 * ** ** * * ** ** 组装仓**也认 `X-Scholar-*` **。
 */

import { AUTH_URL } from '@/core/config';
import { getGatewaySecret, signGatewayHeaders, toHttpHeaders } from '@/core/gateway';

/**
 * GET `/api/admin/roles` —— 查一个用户的角色。
 *
 * @param request 请求
 * @returns 响应
 */
export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const userId = searchParams.get('user_id') ?? '';
  if (!userId) {
    return Response.json(
      { code: 'invalid_request', message: '缺少 user_id' },
      { status: 400 },
    );
  }

  const headers = toHttpHeaders(
    signGatewayHeaders(userId, ['platform_admin'], getGatewaySecret()),
  );

  const response = await fetch(`${AUTH_URL}/api/admin/users/${userId}/roles`, {
    headers,
    cache: 'no-store',
  });

  const body = await response.text();

  return new Response(body, {
    status: response.status,
    headers: { 'Content-Type': 'application/json' },
  });
}
