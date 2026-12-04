/**
 * 跨站认证客户端的测试。
 *
 * **这些测试锁的是「对外契约」**——
 *     · 授权地址的格式（** 站跳过去要带对参数 **）；
 *     · 换票时 secret **只在服务端发 **；
 *     · 失败要变成**带 code 的错误 **（** 前端按 code 显示话术 **）；
 *     · 会话 token **落库的是哈希，** 不是明文 **。
 */

import { describe, expect, it, vi } from 'vitest';

import {
  AuthClient,
  AuthClientError,
  buildClearSessionCookie,
  buildSessionCookie,
  createSession,
  findSession,
  generateSessionToken,
  hashSessionToken,
  readCookie,
  type Session,
  type SessionStore,
  safeCompareHash,
} from '../src/auth-client/index';

const SITE = {
  clientId: 'paper',
  clientSecret: 'test-secret',
  redirectUri: 'https://paper.scholarspace.com/auth/callback',
};

const IDENTITY_URL = 'https://identity.scholarspace.com';

// ══════════════════════════════════════════════════════════
// 授权地址
// ══════════════════════════════════════════════════════════

describe('授权地址', () => {
  it('带齐 client_id / redirect_uri / state', () => {
    const client = new AuthClient({ identityUrl: IDENTITY_URL, site: SITE });
    const url = client.authorizeUrl('state-123');

    expect(url).toContain('/api/v1/auth/session/authorize?');
    expect(url).toContain('client_id=paper');
    expect(url).toContain(`redirect_uri=${encodeURIComponent(SITE.redirectUri)}`);
    expect(url).toContain('state=state-123');
  });

  it('末尾斜杠不会拼出双斜杠', () => {
    const client = new AuthClient({ identityUrl: `${IDENTITY_URL}/`, site: SITE });
    expect(client.authorizeUrl('s')).not.toContain('com//api');
  });
});

// ══════════════════════════════════════════════════════════
// 换票
// ══════════════════════════════════════════════════════════

describe('换票', () => {
  it('成功时返回用户身份', async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        user_id: 'user-1',
        display_name: '张三',
        email: 'zhang@example.com',
        roles: ['member'],
        expires_in: 600,
      }),
    });

    const client = new AuthClient({ identityUrl: IDENTITY_URL, site: SITE, fetchImpl });
    const grant = await client.exchange({ code: 'code-1', state: 'state-1' });

    expect(grant.userId).toBe('user-1');
    expect(grant.displayName).toBe('张三');
    expect(grant.email).toBe('zhang@example.com');
    expect(grant.roles).toEqual(['member']);
    expect(grant.expiresIn).toBe(600);
  });

  it('secret 只在服务端发（⚠️ 绝不能进浏览器）', async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ user_id: 'u', display_name: '', email: '', roles: [], expires_in: 0 }),
    });

    const client = new AuthClient({ identityUrl: IDENTITY_URL, site: SITE, fetchImpl });
    await client.exchange({ code: 'code-1' });

    const call = fetchImpl.mock.calls[0];
    expect(call).toBeTruthy();
    const init = call?.[1] as RequestInit;
    const body = JSON.parse(init.body as string) as Record<string, string>;
    expect(body.client_secret).toBe('test-secret');
    expect(body.redirect_uri).toBe(SITE.redirectUri);
  });

  it('失败时抛带 code 的错误', async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ code: 'invalid_authorization_code', message: '授权码无效' }),
    });

    const client = new AuthClient({ identityUrl: IDENTITY_URL, site: SITE, fetchImpl });

    await expect(client.exchange({ code: 'bad' })).rejects.toThrow(AuthClientError);

    try {
      await client.exchange({ code: 'bad' });
      expect.unreachable('应该抛错');
    } catch (error) {
      expect(error).toBeInstanceOf(AuthClientError);
      expect((error as AuthClientError).code).toBe('invalid_authorization_code');
      expect((error as AuthClientError).status).toBe(400);
    }
  });

  it('响应体不是 JSON 时退化成 server_error', async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => {
        throw new Error('not json');
      },
    });

    const client = new AuthClient({ identityUrl: IDENTITY_URL, site: SITE, fetchImpl });

    try {
      await client.exchange({ code: 'bad' });
      expect.unreachable('应该抛错');
    } catch (error) {
      expect((error as AuthClientError).code).toBe('server_error');
      expect((error as AuthClientError).status).toBe(500);
    }
  });
});

// ══════════════════════════════════════════════════════════
// 会话
// ══════════════════════════════════════════════════════════

/** 内存版会话仓储 —— ** 只给测试用 **。 */
class MemorySessionStore implements SessionStore {
  readonly sessions = new Map<string, Session>();

  create(session: Session): Promise<void> {
    this.sessions.set(session.sessionId, session);
    return Promise.resolve();
  }

  getByTokenHash(tokenHash: string): Promise<Session | null> {
    for (const session of this.sessions.values()) {
      if (safeCompareHash(session.tokenHash, tokenHash)) return Promise.resolve(session);
    }
    return Promise.resolve(null);
  }

  delete(sessionId: string): Promise<void> {
    this.sessions.delete(sessionId);
    return Promise.resolve();
  }

  deleteAllForUser(userId: string): Promise<number> {
    let count = 0;
    for (const [id, session] of this.sessions) {
      if (session.userId === userId) {
        this.sessions.delete(id);
        count += 1;
      }
    }
    return Promise.resolve(count);
  }
}

describe('站本地会话', () => {
  it('落库的是哈希，不是明文', async () => {
    const store = new MemorySessionStore();
    const { session, token } = await createSession(store, { userId: 'user-1' });

    expect(session.tokenHash).not.toBe(token);
    expect(session.tokenHash).toBe(hashSessionToken(token));
    expect(session.tokenHash).toHaveLength(64);
  });

  it('用 token 能找回会话', async () => {
    const store = new MemorySessionStore();
    const { token } = await createSession(store, { userId: 'user-1' });

    const found = await findSession(store, token);
    expect(found?.userId).toBe('user-1');
  });

  it('错的 token 找不到', async () => {
    const store = new MemorySessionStore();
    await createSession(store, { userId: 'user-1' });

    expect(await findSession(store, 'wrong-token')).toBeNull();
  });

  it('过期的会话不算有效', async () => {
    const store = new MemorySessionStore();
    const { session, token } = await createSession(store, { userId: 'user-1' });

    //  ** 手动改过期时间 **——** 模拟时间到了 **。
    store.sessions.set(session.sessionId, { ...session, expiresAt: Date.now() - 1000 });

    expect(await findSession(store, token)).toBeNull();
  });

  it('token 每次都不一样', () => {
    const tokens = new Set(Array.from({ length: 100 }, () => generateSessionToken()));
    expect(tokens.size).toBe(100);
  });
});

// ══════════════════════════════════════════════════════════
// Cookie
// ══════════════════════════════════════════════════════════

describe('会话 Cookie', () => {
  it('带 HttpOnly + SameSite=Lax + Path=/', () => {
    const cookie = buildSessionCookie({ name: 'paper_session', value: 'abc' });

    expect(cookie).toContain('paper_session=abc');
    expect(cookie).toContain('HttpOnly');
    expect(cookie).toContain('SameSite=Lax');
    expect(cookie).toContain('Path=/');
  });

  it('生产环境才带 Secure', () => {
    expect(buildSessionCookie({ name: 'a', value: 'b' })).not.toContain('Secure');
    expect(buildSessionCookie({ name: 'a', value: 'b', secure: true })).toContain('Secure');
  });

  it('不设 domain（⚠️ 设了就是「共享 cookie 域」）', () => {
    const cookie = buildSessionCookie({ name: 'a', value: 'b' });
    expect(cookie).not.toContain('Domain=');
  });

  it('删除的 cookie 用同一个 path', () => {
    const cookie = buildClearSessionCookie({ name: 'paper_session' });
    expect(cookie).toContain('Max-Age=0');
    expect(cookie).toContain('Path=/');
  });

  it('能从 Cookie 头里取值', () => {
    expect(readCookie('a=1; paper_session=xyz; b=2', 'paper_session')).toBe('xyz');
    expect(readCookie('a=1', 'paper_session')).toBeNull();
    expect(readCookie(null, 'paper_session')).toBeNull();
  });

  it('值里的特殊字符要转义', () => {
    const cookie = buildSessionCookie({ name: 's', value: 'a b;c' });
    expect(cookie).toContain('s=a%20b%3Bc');
    expect(readCookie(cookie.split(';')[0] ?? '', 's')).toBe('a b;c');
  });
});
