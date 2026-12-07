/* *
 * 管理面板的数据访问 —— ** 全走本 app 的 `/api/admin/*` **。
 *
 * ⚠️ ** 浏览器**永远**不直接**调 identity **——
 * ** ** * * ** ** 签名**要在服务端做 **。
 */

/** 账号列表项。*/
export interface AdminUser {
  /** 用户 ID。*/
  user_id: string;
  /** 邮箱。*/
  email: string;
  /** 昵称。*/
  display_name: string;
  /** 邮箱验证了吗。*/
  email_verified: boolean;
  /** 账号是不是活跃的。*/
  is_active: boolean;
  /** 注册时间。*/
  created_at: string;
}

/** 一条安全事件。*/
export interface AdminAuditEvent {
  /** 事件 ID。*/
  event_id: string;
  /** 事件类型。*/
  event_type: string;
  /** 发生时间。*/
  occurred_at: string;
  /** 涉及哪个账号。*/
  account: string;
  /** 来源 IP。*/
  ip: string;
  /** 为什么。*/
  reason: string;
  /** 附加信息。*/
  metadata: Record<string, string>;
}

/** 安全事件列表。*/
export interface AdminAuditList {
  /** 事件。*/
  items: AdminAuditEvent[];
  /** 一共多少条。*/
  total: number;
  /** 还有更多吗。*/
  has_more: boolean;
}

/** 一条同意记录。*/
export interface AdminConsent {
  /** 哪个站。*/
  client_id: string;
  /** 哪个用户。*/
  user_id: string;
  /** 同意了什么范围。*/
  scopes: string[];
  /** 什么时候同意的。*/
  granted_at: string;
  /** 撤销了吗。*/
  revoked_at: string;
}

/** 同意记录列表。*/
export interface AdminConsentList {
  /** 记录。*/
  items: AdminConsent[];
  /** 一共多少条。*/
  total: number;
}

/** 角色的查询结果。*/
export interface AdminRoles {
  /** 用户 ID。*/
  user_id: string;
  /** 角色。*/
  roles: string[];
  /** 账号状态。*/
  status: string;
}

/**
 * 读错误消息。
 *
 * ⚠️ ** 错误码**是**不带前缀**的 **——
 * ** ** * * ** 后端**统一发 `{ code, message }` **。
 *
 * @param response 响应
 * @returns 错误消息
 */
async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { message?: string };
    return body.message ?? `请求失败（HTTP ${response.status}）`;
  } catch {
    return `请求失败（HTTP ${response.status}）`;
  }
}

/**
 * 列账号。
 *
 * @param limit 一页多少条
 * @param offset 跳过多少条
 * @returns 账号列表
 */
export async function fetchUsers(limit = 50, offset = 0): Promise<AdminUser[]> {
  const response = await fetch(`/api/admin/users?limit=${limit}&offset=${offset}`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return (await response.json()) as AdminUser[];
}

/**
 * 查安全事件。
 *
 * @param eventType 只看这个类型
 * @param limit 一页多少条
 * @param offset 跳过多少条
 * @returns 事件列表
 */
export async function fetchAudit(
  eventType = '',
  limit = 50,
  offset = 0,
): Promise<AdminAuditList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (eventType) {
    query.set('event_type', eventType);
  }
  const response = await fetch(`/api/admin/audit?${query.toString()}`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return (await response.json()) as AdminAuditList;
}

/**
 * 查同意记录。
 *
 * @param userId 只看这个用户的
 * @param limit 一页多少条
 * @param offset 跳过多少条
 * @returns 同意记录
 */
export async function fetchConsents(
  userId = '',
  limit = 50,
  offset = 0,
): Promise<AdminConsentList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (userId) {
    query.set('user_id', userId);
  }
  const response = await fetch(`/api/admin/consents?${query.toString()}`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return (await response.json()) as AdminConsentList;
}

/**
 * 查一个用户的角色。
 *
 * @param userId 用户 ID
 * @returns 角色
 */
export async function fetchRoles(userId: string): Promise<AdminRoles> {
  const response = await fetch(`/api/admin/roles?user_id=${encodeURIComponent(userId)}`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return (await response.json()) as AdminRoles;
}
