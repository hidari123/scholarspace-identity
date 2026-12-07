/**
 * MFA 的 API —— ** 二次验证 **。
 *
 * ⚠️ ** 为什么单独一个文件** ——
 *   `api/index.ts` 是「登录注册」相关的，
 *   **MFA 是另一件事**，** 混在一起会越滚越大 **。
 */

/** 后端基址。 */
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/**
 * 带状态码的错误 —— ** 页面要靠它判断「是不是没登录」**。
 */
export class MfaApiError extends Error {
  /** HTTP 状态码。 */
  status: number;

  /** 错误码。 */
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = 'MfaApiError';
    this.status = status;
    this.code = code;
  }
}

/**
 * 读错误响应。
 *
 * @param response HTTP 响应
 * @returns 错误
 */
async function readError(response: Response): Promise<MfaApiError> {
  let code = 'mfa_unknown';
  let message = '二次验证失败';
  try {
    const body = await response.json();
    const detail = body?.detail ?? body;
    code = detail?.code ?? code;
    message = detail?.message ?? message;
  } catch {
    //  ** ⚠️ 响应不是 JSON **——** 用默认值 **。
  }
  return new MfaApiError(response.status, code, message);
}

/**
 * 发请求。
 *
 * @param path 路径
 * @param init 请求选项
 * @returns 响应体
 * @throws MfaApiError 请求失败
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    ...init,
  });

  if (!response.ok) {
    throw await readError(response);
  }

  return (await response.json()) as T;
}

/** WebAuthn 的注册参数。 */
export interface WebAuthnCreationOptions {
  challenge: string;
  rp: { id: string; name: string };
  user: { id: string; name: string; displayName: string };
  pubKeyCredParams: { type: string; alg: number }[];
  timeout: number;
  attestation: string;
  authenticatorSelection: {
    residentKey?: string;
    userVerification?: string;
  };
}

/** WebAuthn 的登录参数。 */
export interface WebAuthnRequestOptions {
  challenge: string;
  timeout: number;
  userVerification: string;
  allowCredentials: { type: string; id: string; transports?: string[] }[];
}

/** 已启用的二次验证方式。 */
export interface MfaMethods {
  methods: string[];
}

/** 通行密钥凭据 —— ** 浏览器给的结构 **。 */
export interface PublicKeyCredentialJson {
  id: string;
  rawId: string;
  type: string;
  response: {
    clientDataJSON: string;
    authenticatorData?: string;
    signature?: string;
    userHandle?: string | null;
    attestationObject?: string;
    transports?: string[];
  };
}

/**
 * 列出已启用的二次验证方式。
 *
 * @returns 方式列表
 */
export async function fetchMfaMethods(): Promise<MfaMethods> {
  return request<MfaMethods>('/api/v1/auth/mfa/methods');
}

/**
 * 开始注册通行密钥。
 *
 * @returns 注册参数
 */
export async function beginWebAuthnRegistration(): Promise<WebAuthnCreationOptions> {
  return request<WebAuthnCreationOptions>('/api/v1/auth/mfa/webauthn/register/begin', {
    method: 'POST',
  });
}

/**
 * 完成注册通行密钥。
 *
 * @param credential 浏览器给的凭据
 * @param name 设备名
 * @returns 凭据信息
 */
export async function completeWebAuthnRegistration(
  credential: PublicKeyCredentialJson,
  name = '',
): Promise<{ credential_id: string; name: string; transports: string[] }> {
  return request('/api/v1/auth/mfa/webauthn/register/complete', {
    method: 'POST',
    body: JSON.stringify({ credential, name }),
  });
}

/**
 * 开始通行密钥验证。
 *
 * @returns 验证参数
 */
export async function beginWebAuthnAuthentication(): Promise<WebAuthnRequestOptions> {
  return request<WebAuthnRequestOptions>('/api/v1/auth/mfa/webauthn/authenticate/begin', {
    method: 'POST',
  });
}

/**
 * 绑定 TOTP。
 *
 * @param account 账户名
 * @returns 密钥和 URI
 */
export async function beginTotpEnrollment(account = ''): Promise<{ secret: string; uri: string }> {
  return request('/api/v1/auth/mfa/totp/enroll', {
    method: 'POST',
    body: JSON.stringify({ account }),
  });
}

/**
 * 确认 TOTP。
 *
 * @param code App 上的 6 位码
 */
export async function confirmTotp(code: string): Promise<void> {
  await request('/api/v1/auth/mfa/totp/confirm', {
    method: 'POST',
    body: JSON.stringify({ code }),
  });
}

/**
 * 完成 MFA —— ** 换正式会话 **。
 *
 * @param challenge 登录时发的挑战
 * @param method 验证方式
 * @param code TOTP 码
 * @param credential 通行密钥凭据
 * @returns 会话信息
 */
export async function completeMfa(
  challenge: string,
  method: 'totp' | 'webauthn',
  code = '',
  credential?: PublicKeyCredentialJson,
): Promise<{ user_id: string; expires_at: string }> {
  return request('/api/v1/auth/mfa/complete', {
    method: 'POST',
    body: JSON.stringify({ challenge, method, code, credential }),
  });
}

// ══════════════════════════════════════════════════════════
// 浏览器侧
// ══════════════════════════════════════════════════════════

/**
 * base64url 编码（** 不带 padding **）。
 *
 * ⚠️ ** WebAuthn 的 challenge 是 base64url **——
 * ** ** 浏览器那边要**原样传回去** **。
 *
 * @param buffer 字节
 * @returns 字符串
 */
export function bufferToBase64Url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

/**
 * base64url 解码。
 *
 * @param text 字符串
 * @returns 字节
 */
export function base64UrlToBuffer(text: string): ArrayBuffer {
  const padded = text.replace(/-/g, '+').replace(/_/g, '/');
  const binary = atob(padded + '='.repeat((4 - (padded.length % 4)) % 4));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

/**
 * 调浏览器的 WebAuthn API —— ** 注册 **。
 *
 * ⚠️ ** ⚠️ 必须做「用户手势」检查 **——
 * ** ** 浏览器要求 `navigator.credentials.create()` **必须在用户手势里调 **。
 *
 * @param options 注册参数
 * @returns 凭据（** JSON 形态 **）
 */
export async function createCredential(
  options: WebAuthnCreationOptions,
): Promise<PublicKeyCredentialJson> {
  const credential = (await navigator.credentials.create({
    publicKey: {
      challenge: base64UrlToBuffer(options.challenge),
      rp: options.rp,
      user: {
        id: base64UrlToBuffer(options.user.id),
        name: options.user.name,
        displayName: options.user.displayName,
      },
      pubKeyCredParams: options.pubKeyCredParams as PublicKeyCredentialParameters[],
      timeout: options.timeout,
      attestation: options.attestation as AttestationConveyancePreference,
      authenticatorSelection: options.authenticatorSelection as AuthenticatorSelectionCriteria,
    },
  })) as PublicKeyCredential | null;

  if (!credential) {
    throw new Error('没有拿到凭据');
  }

  const response = credential.response as AuthenticatorAttestationResponse;
  return {
    id: credential.id,
    rawId: bufferToBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bufferToBase64Url(response.clientDataJSON),
      attestationObject: bufferToBase64Url(response.attestationObject),
      transports: response.getTransports?.() ?? [],
    },
  };
}

/**
 * 调浏览器的 WebAuthn API —— ** 验证 **。
 *
 * @param options 验证参数
 * @returns 凭据（** JSON 形态 **）
 */
export async function getCredential(
  options: WebAuthnRequestOptions,
): Promise<PublicKeyCredentialJson> {
  const credential = (await navigator.credentials.get({
    publicKey: {
      challenge: base64UrlToBuffer(options.challenge),
      timeout: options.timeout,
      userVerification: options.userVerification as UserVerificationRequirement,
      allowCredentials: options.allowCredentials.map((item) => ({
        type: 'public-key',
        id: base64UrlToBuffer(item.id),
        transports: item.transports as AuthenticatorTransport[],
      })),
    },
  })) as PublicKeyCredential | null;

  if (!credential) {
    throw new Error('没有拿到凭据');
  }

  const response = credential.response as AuthenticatorAssertionResponse;
  return {
    id: credential.id,
    rawId: bufferToBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bufferToBase64Url(response.clientDataJSON),
      authenticatorData: bufferToBase64Url(response.authenticatorData),
      signature: bufferToBase64Url(response.signature),
      userHandle: response.userHandle ? bufferToBase64Url(response.userHandle) : null,
    },
  };
}
