/**
 * 同意流程的 API —— ** 「要不要同意」**。
 *
 * ⚠️ ** 为什么单独一个文件** ——
 *   `api/index.ts` 是「登录注册」相关的，
 *   **授权同意**是另一件事 **，** 混在一起会越滚越大 **。
 */

/** 后端基址。 */
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/** 「要同意什么」。 */
export interface ConsentInfo {
  /** 申请授权的 client。 */
  client_id: string;
  /** client 名字 —— ** 显示给用户看 **。 */
  client_name: string;
  /** client 描述。 */
  client_description: string;
  /** 申请的范围。 */
  scopes: string[];
}

/** 同意 / 拒绝的结果。 */
export interface ConsentDecision {
  /** 授权地址 —— ** 同意后往哪跳 **。 */
  authorization_url: string;
  /** 站带的状态。 */
  state: string;
}

/**
 * 带状态码的错误。
 */
export class ConsentApiError extends Error {
  /** HTTP 状态码。 */
  status: number;

  /** 错误码。 */
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = 'ConsentApiError';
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
async function readError(response: Response): Promise<ConsentApiError> {
  let code = 'consent_unknown';
  let message = '授权失败';
  try {
    const body = await response.json();
    const detail = body?.detail ?? body;
    code = detail?.code ?? code;
    message = detail?.message ?? message;
  } catch {
    //  ** ⚠️ 响应不是 JSON **——** 用默认值 **。
  }
  return new ConsentApiError(response.status, code, message);
}

/**
 * 查「要同意什么」。
 *
 * @param requestId 同意请求 ID
 * @returns 同意信息
 * @throws ConsentApiError 请求失败
 */
export async function fetchConsentInfo(requestId: string): Promise<ConsentInfo> {
  const response = await fetch(
    `${BASE}/api/v1/auth/session/consent?request_id=${encodeURIComponent(requestId)}`,
    {
      credentials: 'include',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
    },
  );

  if (!response.ok) {
    throw await readError(response);
  }

  return (await response.json()) as ConsentInfo;
}

/**
 * 提交同意 / 拒绝。
 *
 * @param requestId 同意请求 ID
 * @param granted 同不同意
 * @returns 授权地址
 * @throws ConsentApiError 请求失败
 */
export async function submitConsent(requestId: string, granted: boolean): Promise<ConsentDecision> {
  const response = await fetch(`${BASE}/api/v1/auth/session/consent`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ request_id: requestId, granted }),
  });

  if (!response.ok) {
    throw await readError(response);
  }

  return (await response.json()) as ConsentDecision;
}
