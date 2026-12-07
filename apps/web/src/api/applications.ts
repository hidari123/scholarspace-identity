/**
 * 应用列表 API —— ** 门户要显示哪些应用 **。
 *
 * ⚠️ **为什么单独一个文件** ——
 *   `api/index.ts` 是「认证」相关的，
 *   **门户列表是另一件事 **，** 混在一起会越滚越大 **。
 *
 * ⚠️ ** 后端已经过滤过了 **——
 *   ** 「用户能不能用这个应用」是权限问题 **，
 *   ** 必须在后端判断 **（** 前端判断等于没判断 **）。
 */

/** 后端基址。 */
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8002';

/** 一个应用。 */
export interface ApplicationItem {
  app_id: string;
  name: string;
  launch_url: string;
  description?: string;
  publisher?: string;
  icon?: { kind?: string; value?: string };
  allowed_roles?: string[];
  hidden_from_portal?: boolean;
  order?: number;
}

/**
 * 带状态码的错误 —— ** 页面要靠它判断「是不是没登录」**。
 */
export class ApiError extends Error {
  /** HTTP 状态码。 */
  status: number;

  /** 错误码。 */
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

/**
 * 取应用列表。
 *
 * @returns 应用列表
 * @throws ApiError 未登录或后端出错
 */
export async function fetchApplications(): Promise<ApplicationItem[]> {
  const response = await fetch(`${BASE}/api/v1/auth/applications`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
  });

  if (!response.ok) {
    let code = 'server_error';
    let message = '应用列表加载失败';
    try {
      const body = await response.json();
      code = body?.code ?? code;
      message = body?.message ?? message;
    } catch {
      //  ** ⚠️ 响应不是 JSON **——** 用默认值 **。
    }
    throw new ApiError(response.status, code, message);
  }

  return (await response.json()) as ApplicationItem[];
}
