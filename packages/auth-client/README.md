# `@scholarspace/auth-client`

> **scholarspace 跨站认证客户端** —— **「一次登录，全站通行」**。

---

## 这个包解决什么

**每个站独立部署 ⇒ 独立域名 ⇒ 独立 cookie** ——
**identity 的 cookie，paper 站读不到。**

**⇒ 用户在 identity 登录一次，去 paper / slides / community 都该是同一个人。**

**5 个站都需要同一套逻辑：**

```
① 未登录 → 跳 identity 申请过站票
② 回调   → 拿 code 换身份
③ 换到   → 建「本站自己的会话」
```

**⇒ 如果每个站各写一遍，5 个站必然写出 5 种** —— **安全漏洞和边界 case 都会漏。**

**⇒ 所以收进这个包** —— **一处实现，5 个站共用。**

---

## ⚠️ 只在「服务端」用

**`clientSecret` 绝不能进浏览器** —— **任何拿到 secret 的人都能冒名换票。**

**⇒ 不要在 `'use client'` 的组件里 import 这个包。**

---

## 用法

### ① 浏览器该去哪儿

```ts
import { AuthClient } from '@scholarspace/auth-client';

const client = new AuthClient({
  identityUrl: process.env.IDENTITY_URL!,
  site: {
    clientId: process.env.SITE_CLIENT_ID!,
    clientSecret: process.env.SITE_CLIENT_SECRET!,
    redirectUri: `${process.env.SITE_ORIGIN}/auth/callback`,
  },
});

redirect(client.authorizeUrl(randomState));
```

### ② 回调时换票

```ts
const grant = await client.exchange({ code, state });
// → { userId, displayName, email, roles, expiresIn }
```

### ③ 建「本站自己的会话」

**⇒ 每个站有自己的数据库，所以仓储由各站实现。**

```ts
import { createSession, type SessionStore } from '@scholarspace/auth-client';

const store: SessionStore = {
  async create(session) {
    /* 落库 */
  },
  async getByTokenHash(hash) {
    /* 查库 */
  },
  async delete(sessionId) {
    /* 删 */
  },
  async deleteAllForUser(userId) {
    /* 「退出所有设备」 */
  },
};

const { token } = await createSession(store, { userId: grant.userId });
// → token 只在这一次出现，之后谁都拿不到了
```

### ④ 设 Cookie

```ts
import { buildSessionCookie } from '@scholarspace/auth-client';

const cookie = buildSessionCookie({
  name: 'paper_session',
  value: token,
  maxAge: 30 * 24 * 3600,
  secure: process.env.NODE_ENV === 'production',
});
// → paper_session=xxx; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000
```

---

## 设计要点

### 为什么不用 JWT

**现有会话模型已经明确选过 opaque**（见 `packages/services/auth` 的 `domain/identity.py`）：

- JWT 没法立刻撤销 —— 用户「退出所有设备」做不到
- 会话要能被审计（谁在哪台设备上登的），JWT 做不到
- Cookie 要能立即失效 —— 账号被停用时

**⇒ 跨站沿用同一套思路**：identity 发的是**一次性授权码**（不是长期凭证），各站换到的是**自己的会话**。

### `redirect_uri` 是精确匹配

```
白名单：https://paper.scholarspace.com/auth/callback
攻击：  https://paper.scholarspace.com.evil.com/auth/callback
                            ↑ startswith 会放行！
```

**⇒ 必须是全等匹配。** 后端那边也是这么实现的。

### Cookie 不设 `domain`

**各站独立域名** —— **设了 `domain` 就成了「共享 cookie 域」**，**一个站被 XSS 了，所有站沦陷**。

**⇒ 而且「独立部署」意味着各站可能不在同一个父域下**，**设了反而可能不生效。**

---

## 发布

**⚠️ 发 npm 之前要人工审核。**

```bash
pnpm build
pnpm pack --pack-destination <dir>
```

**发布态的 `exports` 在 `package.json` 的 `publishConfig.exports` 里** —— **指向 `dist/`**，**开发态指 `src/`**。

---

## 测试

```bash
pnpm test        # 17 个测试
pnpm verify      # typecheck + lint + test + build
```
