/**
 * 部署配置 —— **「每个项目独立运行」的开关都在这里**。
 *
 * ======================================================================
 * ⚠️ 这个文件解决什么问题
 * ======================================================================
 *
 * ** 以前地址散在 8 个文件里 **——
 * ```
 * packages/auth-client/src/auth-client/client.ts   ← 不读 env，调用方传
 * packages/auth-client/src/auth-client/index.ts     ← 文档里写 env
 * apps/web/next.config.ts                            ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/proxy.ts                                  ← IDENTITY_URL
 * apps/web/src/api/index.ts                          ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/src/api/mfa.ts                            ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/src/api/session.ts                        ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/src/api/consent.ts                        ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/src/api/applications.ts                   ← NEXT_PUBLIC_API_BASE_URL
 * apps/web/src/core/cross-site.ts                    ← IDENTITY_URL ?? NEXT_PUBLIC_...
 * ```
 *
 * ** ⇒ 每处一个 fallback **，
 * ** ** ** 「配错了」**的表现各不相同 **——
 * ** ** ** 有的走默认、有的走 env、有的根本不读 **。
 *
 * ** ⇒ 收口到这里 **——** 一处解析，全站共用 **。
 *
 * ======================================================================
 * ⚠️ 三种部署形态
 * ======================================================================
 *
 * | 形态 | 谁能注册 | 管理员 | 账号 |
 * |---|---|---|---|
 * | ** `development` ** | 全部开放 | 种子脚本建 | 共享 |
 * | ** `hosted` ** | 公开 / 邀请 | 我们这边管 | 共享 |
 * | ** `self-hosted` ** | 由部署方定 | 部署方自己种子 | 部署方自己的 |
 *
 * ** ⇒ 「独立部署」**只是**连接地址不同 **——
 * ** ** ** ** 代码**一套 **，** ** ** 配置**不同 **。
 *
 * ======================================================================
 * ⚠️ 为什么这个文件能进浏览器
 * ======================================================================
 *
 * ** 它**只读 `NEXT_PUBLIC_*` 和 `PUBLIC_*` **——
 * ** ** ** ** 不碰任何 secret **。
 *
 * ** ⇒ 所以前端可以直接 import **——
 * ** ** ** ** 后端地址**统一从这里来 **。
 *
 * ** ⚠️ ** secret 在哪 **——
 * ** ** ** `clientSecret` **只在服务端用 **（** `types.ts` 里已经分开了 **）**。
 */

/** 部署形态。 */
export type DeploymentMode = 'development' | 'hosted' | 'self-hosted';

/** 全部的部署形态 —— ** 用来校验环境变量的值 **。 */
export const DEPLOYMENT_MODES: readonly DeploymentMode[] = ['development', 'hosted', 'self-hosted'];

/**
 * 注册模式。
 *
 * ⚠️ ** 「封闭」不是一档 **——
 * ** ** ** 它等于「公开」**加上**「关掉注册入口」**。
 */
export type RegistrationMode = 'open' | 'invite' | 'closed';

/** 全部的注册模式。 */
export const REGISTRATION_MODES: readonly RegistrationMode[] = ['open', 'invite', 'closed'];

/** 后端地址的默认值 —— ** 本地开发 **。 */
const DEFAULT_IDENTITY_URL = 'http://127.0.0.1:8002';
const DEFAULT_AUTH_URL = 'http://127.0.0.1:8001';

/**
 * 去掉末尾斜杠。
 *
 * ⚠️ ** 为什么统一去掉 **——
 * ** ** ** `http://x/` + `/api/v1` = `http://x//api/v1` **，
 * ** ** ** 有些服务端**不认双斜杠 **。
 *
 * @param url - 地址
 * @returns 去掉末尾斜杠的地址
 */
export function trimUrl(url: string): string {
  return url.replace(/\/+$/, '');
}

/**
 * 配置的来源 —— ** 通常是 `process.env` **。
 *
 * ⚠️ ** 为什么收成一个类型 **——
 * ** ** ** ** 前端和后端读的环境变量前缀不一样 **，
 * ** ** ** ** 测试时也要能塞假值 **。
 */
export interface ConfigSource {
  /**
   * `NEXT_PUBLIC_*` —— ** 能进浏览器 **。
   *
   * ⚠️ ** `| undefined` **是故意的 **——
   * ** ** ** **`exactOptionalPropertyTypes`** 开着的时候 **，
   * ** ** ** ** 显式传 `undefined` **和**不传**是两回事 **。
   */
  readonly NEXT_PUBLIC?: Readonly<Record<string, string | undefined>> | undefined;
  /** `PUBLIC_*` —— ** 能进浏览器 **（** SvelteKit / Astro 之类用这个 **）。 */
  readonly PUBLIC?: Readonly<Record<string, string | undefined>> | undefined;
  /** 不带前缀的 —— ** ⚠️ 只在服务端用 **。 */
  readonly [key: string]: unknown;
}

/**
 * 读一个环境变量 —— ** 前缀 fallback 链 **。
 *
 * ⚠️ ** 为什么 `NEXT_PUBLIC_` 优先 **——
 * ** ** ** Next.js 只把 `NEXT_PUBLIC_*` 注入客户端 **，
 * ** ** ** ** 前端读 `IDENTITY_URL` **永远是 `undefined` **。
 *
 * @param source - 配置来源
 * @param names - 变量名（** 按优先级排 **）
 * @returns 第一个有值的；**都没有返回 `undefined` **
 */
function readEnv(source: ConfigSource, names: readonly string[]): string | undefined {
  for (const name of names) {
    const direct = source[name];
    if (typeof direct === 'string' && direct.trim() !== '') {
      return direct.trim();
    }
  }

  return (
    readPrefixed(source.NEXT_PUBLIC, names, 'NEXT_PUBLIC_') ??
    readPrefixed(source.PUBLIC, names, 'PUBLIC_')
  );
}

/**
 * 在「已经剥掉前缀」的环境变量表里找。
 *
 * ⚠️ ** 为什么剥前缀 **——
 * ** ** ** `process.env.NEXT_PUBLIC` **在 Next.js 里是个对象 **，
 * ** ** ** 里面的 key **不带 `NEXT_PUBLIC_` 前缀 **。
 *
 * @param table - 环境变量表
 * @param names - 变量名（** 带前缀的完整名 **）
 * @param prefix - 要剥掉的前缀
 * @returns 找到的值；**没有返回 `undefined` **
 */
function readPrefixed(
  table: Readonly<Record<string, string | undefined>> | undefined,
  names: readonly string[],
  prefix: string,
): string | undefined {
  if (!table) {
    return undefined;
  }

  for (const name of names) {
    //  ** ⚠️ 先试「带前缀的完整名」**——
    //   ** ** 再试「剥掉前缀的短名」**。
    const candidates = name.startsWith(prefix) ? [name, name.slice(prefix.length)] : [name];

    for (const candidate of candidates) {
      const value = table[candidate];
      if (typeof value === 'string' && value.trim() !== '') {
        return value.trim();
      }
    }
  }

  return undefined;
}

/**
 * 解析出来的配置。
 *
 * ⚠️ ** 地址**分「后端」和「前端」**——
 * ** ** ** ** 前端调的**永远是后端 **，
 * ** ** ** ** 但 Next.js 有时要把 API 走自己的 origin **（** 免 CORS **）。
 */
export interface ResolvedConfig {
  /** 部署形态。 */
  readonly mode: DeploymentMode;

  /** 注册模式。 */
  readonly registration: RegistrationMode;

  /** identity 服务的地址（「你是谁」）。 */
  readonly identityUrl: string;

  /** auth 服务的地址（「你能做什么」）。 */
  readonly authUrl: string;

  /** ⚠️ ** 浏览器直接调的地址 **——
   *  ** `undefined` **⇒ ** ** 直连 identity **（** 跨域 **）；
   *  ** 有值 **⇒ ** ** 走本站的 API 路由 **（** 同源 **，** 免 CORS **）。
   */
  readonly browserApiUrl: string | undefined;

  /** 这个站的 client id。 */
  readonly siteClientId: string;

  /** 这个站的 origin —— ** 用来拼回调地址 **。 */
  readonly siteOrigin: string;
}

/**
 * 解析配置。
 *
 * ⚠️ ** ⚠️ 环境变量名有多个别名 **——
 * ** ** ** 因为历史上起过不同名字 **，
 * ** ** ** ** 老的配置**不用改也能用 **。
 *
 * @param source - 配置来源
 * @returns 解析出来的配置
 */
export function resolveConfig(source: ConfigSource = {}): ResolvedConfig {
  const rawMode = readEnv(source, ['DEPLOYMENT_MODE', 'PUBLIC_DEPLOYMENT_MODE']);
  const mode: DeploymentMode =
    rawMode && (DEPLOYMENT_MODES as readonly string[]).includes(rawMode)
      ? (rawMode as DeploymentMode)
      : 'development';

  const rawRegistration = readEnv(source, ['REGISTRATION_MODE', 'PUBLIC_REGISTRATION_MODE']);
  const registration: RegistrationMode =
    rawRegistration && (REGISTRATION_MODES as readonly string[]).includes(rawRegistration)
      ? (rawRegistration as RegistrationMode)
      : mode === 'development'
        ? 'open'
        : 'invite';

  const identityUrl = trimUrl(
    readEnv(source, [
      'NEXT_PUBLIC_API_BASE_URL',
      'PUBLIC_API_BASE_URL',
      'IDENTITY_URL',
      'PUBLIC_IDENTITY_URL',
    ]) ?? DEFAULT_IDENTITY_URL,
  );

  const authUrl = trimUrl(
    readEnv(source, ['SCHOLARSPACE_AUTH_URL', 'AUTH_URL', 'PUBLIC_AUTH_URL']) ?? DEFAULT_AUTH_URL,
  );

  const browserApiUrlRaw = readEnv(source, [
    'NEXT_PUBLIC_SITE_API_URL',
    'PUBLIC_SITE_API_URL',
    'SITE_API_URL',
  ]);

  return {
    mode,
    registration,
    identityUrl,
    authUrl,
    browserApiUrl: browserApiUrlRaw === undefined ? undefined : trimUrl(browserApiUrlRaw),
    siteClientId:
      readEnv(source, ['NEXT_PUBLIC_SITE_CLIENT_ID', 'PUBLIC_SITE_CLIENT_ID', 'SITE_CLIENT_ID']) ??
      'identity',
    siteOrigin: trimUrl(
      readEnv(source, ['NEXT_PUBLIC_SITE_ORIGIN', 'PUBLIC_SITE_ORIGIN', 'SITE_ORIGIN']) ??
        'http://127.0.0.1:3000',
    ),
  };
}

/**
 * 浏览器该打的地址。
 *
 * ⚠️ ** ⚠️ 为什么这里要再判一次 **——
 * ** ** ** `browserApiUrl` **有值 **⇒ ** ** 走本站代理 **（** 同源 **）；
 * ** ** ** ** 没有 **⇒ ** ** 直连 identity **（** 跨域 **）。
 *
 * @param config - 解析出来的配置
 * @returns 浏览器该打的基础地址
 */
export function browserBaseUrl(config: ResolvedConfig): string {
  return config.browserApiUrl ?? config.identityUrl;
}
