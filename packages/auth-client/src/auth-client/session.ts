/**
 * 站本地会话 —— **「一次登录，全站通行」的落地方式**。
 *
 * ======================================================================
 * 为什么各站要自己存会话
 * ======================================================================
 *
 * ** A 方案（** 各站各存 **）**：
 * - ** 站完全自主 **——
 *   ** ** 不用每次问 identity **，
 *   ** ** identity 挂了站照样能用 **；
 * - ** 跟 identity 现有的会话模型一模一样 **——
 *   ** ** 随机 token + 落库哈希 **。
 *
 * ** ⇒ 这块逻辑** 5 个站都要 **——
 * ** ** 收进这个包，** 免得各站各写一遍 **。
 *
 * ======================================================================
 * ⚠️ 这块要落库，** 不能纯靠这个包 **
 * ======================================================================
 *
 * ** 各站的数据库不一样 **——
 * ** ** 这个包给的是「算法」**，** 仓储由各站自己实现 **。
 *
 * ** 例 **：
 * ```ts
 * // 站自己的仓储
 * class PaperSessionStore implements SessionStore {
 *   async create(userId: string): Promise<Session> { ... }
 *   async getByTokenHash(hash: string): Promise<Session | null> { ... }
 * }
 * ```
 */

import { createHash, randomBytes, timingSafeEqual } from 'node:crypto';

export interface Session {
  /** 会话 id。 */
  readonly sessionId: string;
  /** 用户 id。 */
  readonly userId: string;
  /** ** token 的哈希 **——** 明文不落库 **。 */
  readonly tokenHash: string;
  /** 创建时间（** Unix 毫秒 **）。 */
  readonly createdAt: number;
  /** 过期时间（** Unix 毫秒 **）。 */
  readonly expiresAt: number;
  /** 什么设备登的 —— ** 审计用 **。 */
  readonly userAgent: string;
}

/** 会话仓储 —— ** 各站自己实现 **。 */
export interface SessionStore {
  /** 存一个会话。 */
  create(session: Session): Promise<void>;
  /** 按 token 哈希查会话。 */
  getByTokenHash(tokenHash: string): Promise<Session | null>;
  /** 删一个会话。 */
  delete(sessionId: string): Promise<void>;
  /** 删掉某个用户的全部会话 —— ** 「退出所有设备」用 **。 */
  deleteAllForUser(userId: string): Promise<number>;
}

/** 建会话的结果 —— ** 明文 token **只在这一次出现 **。 */
export interface CreatedSession {
  /** 会话。 */
  readonly session: Session;
  /** 明文 token —— ** ⚠️ 只在这一次返回 **。 */
  readonly token: string;
}

/**
 * 生成 token。
 *
 * ** ⚠️ 32 字节随机 **——
 * ** ** 用 `crypto.randomBytes`（** 不是 `Math.random` **）**。
 *
 * @returns URL 安全的 token
 */
export function generateSessionToken(): string {
  return randomBytes(32).toString('base64url');
}

/**
 * 算 token 的哈希。
 *
 * ** ⚠️ 落库的是哈希，** 不是明文 **——
 * ** ** 数据库泄露了也拿不到可直接用的 token **。
 *
 * @param token 明文 token
 * @returns sha256 哈希（** hex **）
 */
export function hashSessionToken(token: string): string {
  return createHash('sha256').update(token, 'utf8').digest('hex');
}

/**
 * 常数时间比较两个哈希。
 *
 * ** ⚠️ `===` 会在第一个不同的字节就返回 **——
 * ** ** 攻击者能靠响应时间「猜」出哈希 **。
 *
 * @param a 哈希 a
 * @param b 哈希 b
 * @returns 一样返回 `true`
 */
export function safeCompareHash(a: string, b: string): boolean {
  const bufA = Buffer.from(a, 'utf8');
  const bufB = Buffer.from(b, 'utf8');
  if (bufA.length !== bufB.length) return false;
  return timingSafeEqual(bufA, bufB);
}

export interface CreateSessionOptions {
  /** 用户 id。 */
  readonly userId: string;
  /** 有效期（** 天 **）——** 默认 30 天 **。 */
  readonly days?: number | undefined;
  /** 什么设备登的 —— ** 审计用 **。 */
  readonly userAgent?: string | undefined;
}

/**
 * 建一个会话。
 *
 * ** ⇒ 明文 token **只在返回值里出现一次 **——
 * ** ** 调用方要立刻发给浏览器 **，
 * ** ** 之后谁都拿不到了 **。
 *
 * @param store 会话仓储
 * @param options 参数
 * @returns 会话 + 明文 token
 */
export async function createSession(
  store: SessionStore,
  options: CreateSessionOptions,
): Promise<CreatedSession> {
  const token = generateSessionToken();
  const now = Date.now();
  const days = options.days ?? 30;

  const session: Session = {
    sessionId: randomBytes(16).toString('hex'),
    userId: options.userId,
    tokenHash: hashSessionToken(token),
    createdAt: now,
    expiresAt: now + days * 24 * 3600 * 1000,
    userAgent: options.userAgent ?? '',
  };

  await store.create(session);
  return { session, token };
}

/**
 * 按 token 找会话。
 *
 * ** ⇒ 查到了还要检查过期 **——
 * ** ** 过期的不算有效 **。
 *
 * @param store 会话仓储
 * @param token 明文 token
 * @returns 会话；没有或过期返回 `null`
 */
export async function findSession(store: SessionStore, token: string): Promise<Session | null> {
  const session = await store.getByTokenHash(hashSessionToken(token));
  if (!session) return null;
  if (session.expiresAt <= Date.now()) return null;
  return session;
}
