/* *
 * 网关签名 —— ** 只在服务端做 **。
 *
 * ======================================================================
 * ⚠️ 为什么签名不能在浏览器里做
 * ======================================================================
 *
 * ** 网关密钥**是**跨仓调用的身份证明 **——
 * ** ** ** ** 浏览器**一旦拿到它 **，
 * ** ** * * ** 任何人都能**调管理端点 **。
 *
 * ** ⇒ ** 密钥**只能待在 ** Next.js 的服务端 **，
 * ** ** * * ** 浏览器**通过 ** `/api/admin/*` **路由**间接访问 **。
 *
 * ======================================================================
 * ⚠️ 签名协议（跟组装仓一模一样）
 * ======================================================================
 *
 * ```
 * X-Scholar-User-Id: <uuid>
 * X-Scholar-Roles: admin,editor
 * X-Scholar-Ts: <unix ts>
 * X-Scholar-Sig: <HMAC-SHA256(user_id:roles:ts, GATEWAY_SECRET)>
 * ```
 *
 * ** ⇒ ** payload 格式**差一个字符就验不过 **。
 */

import { createHmac } from 'node:crypto';

/** 签名有效期（秒）—— ** 跟组装仓一致 **。*/
export const SIGNATURE_TTL_SECONDS = 60;

/** 网关密钥的环境变量名。*/
export const GATEWAY_SECRET_ENV = 'SCHOLARSPAWN_GATEWAY_SECRET';

/** 网关头。*/
export interface GatewayHeaders {
  /** 用户 ID。*/
  userId: string;
  /** 角色（逗号分隔）。*/
  roles: string;
  /** 时间戳。*/
  timestamp: string;
  /** 签名。*/
  signature: string;
}

/**
 * 造一组网关签名头。
 *
 * @param userId 用户 ID
 * @param roles 角色列表
 * @param secret 网关密钥
 * @param timestamp Unix 时间戳（默认当前）
 * @returns 网关头
 */
export function signGatewayHeaders(
  userId: string,
  roles: string[],
  secret: string,
  timestamp?: number,
): GatewayHeaders {
  const rolesStr = roles.join(',');
  const ts = String(timestamp ?? Math.floor(Date.now() / 1000));
  const payload = `${userId}:${rolesStr}:${ts}`;

  const signature = createHmac('sha256', secret).update(payload).digest('hex');

  return { userId, roles: rolesStr, timestamp: ts, signature };
}

/**
 * 把网关头变成 HTTP 头。
 *
 * @param headers 网关头
 * @returns HTTP 头
 */
export function toHttpHeaders(headers: GatewayHeaders): Record<string, string> {
  return {
    'X-Scholar-User-Id': headers.userId,
    'X-Scholar-Roles': headers.roles,
    'X-Scholar-Ts': headers.timestamp,
    'X-Scholar-Sig': headers.signature,
  };
}

/**
 * 拿网关密钥。
 *
 * ⚠️ ** 没配 **⇒ ** ** 抛错 **——
 * ** ** * ** ** 不是「用空字符串」**，
 * ** ** * * ** ** 空密钥**等于**没有鉴权 **。
 *
 * @returns 网关密钥
 * @throws 没配密钥
 */
export function getGatewaySecret(): string {
  const secret = process.env[GATEWAY_SECRET_ENV] ?? '';
  if (!secret) {
    throw new Error(`网关密钥未配置：请设置环境变量 ${GATEWAY_SECRET_ENV}`);
  }
  return secret;
}
