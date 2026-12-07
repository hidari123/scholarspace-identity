/**
 * 授权同意表单 —— ** 「要不要让这个站知道我是谁」**。
 *
 * ======================================================================
 * 为什么要有这个
 * ======================================================================
 *
 * ** 「用户登录了 identity」**不等于**
 * ** 「用户同意让这个站知道我是谁」**。
 *
 * ** ⇒ 第一次授权某个站 **⇒ ** **要问用户 **。
 *
 * ======================================================================
 * ⚠️ 为什么范围要列出来
 * ======================================================================
 *
 * ** OAuth 的核心 **——
 * ** ** 用户要**看得见**自己同意了什么 **。
 *
 * ** ⇒ 列出申请的范围 **，** 而不是一句「是否同意」**。
 */

'use client';

import { Alert, Button, Listy, Space, Typography } from '@scholarspace/ui';
import { useCallback, useState } from 'react';

export interface ConsentFormProps {
  /** 申请授权的站。 */
  clientName: string;

  /** 站的一句介绍。 */
  clientDescription?: string | undefined;

  /** 申请的范围。 */
  scopes: string[];

  /** 同意回调 —— ** 成功返回 `undefined`，** 失败返回错误 key **。 */
  onDecision: (granted: boolean) => Promise<string | undefined>;

  /** 加载中。 */
  loading?: boolean | undefined;
}

/**
 * 范围的可读名字。
 *
 * ⚠️ ** 为什么在这里翻译 **——
 *   ** 范围是「字符串」**（** 注册表里定义的 **），
 *   ** ** ** 前端要把它变成人能看懂的话 **。
 */
const SCOPE_LABELS: Record<string, string> = {
  profile: '你的基本资料（昵称、头像）',
  email: '你的邮箱地址',
  roles: '你的角色权限',
};

/**
 * 授权同意表单。
 *
 * @param props 组件属性
 * @returns 渲染结果
 */
export function ConsentForm({
  clientName,
  clientDescription,
  scopes,
  onDecision,
  loading = false,
}: ConsentFormProps) {
  const [error, setError] = useState<string | undefined>(undefined);
  const [busy, setBusy] = useState(false);

  const handle = useCallback(
    async (granted: boolean) => {
      setBusy(true);
      setError(undefined);
      try {
        const key = await onDecision(granted);
        if (key) {
          setError(key);
        }
      } finally {
        setBusy(false);
      }
    },
    [onDecision],
  );

  return (
    <div className="flex flex-col gap-4">
      <div>
        <Typography.Title level={5}>授权请求</Typography.Title>
        <Typography.Text type="secondary">
          <strong>{clientName}</strong> 想访问你的身份信息。
          {clientDescription ? ` ${clientDescription}` : ''}
        </Typography.Text>
      </div>

      {error ? <Alert title={error} type="error" /> : null}

      {/*
        ⚠️ ** 为什么用 `Listy` 而不是 `List` **——
        ** ** AntD 6 里 `List` 已经废弃 **，
        ** ** ** 官方说「用 `Listy` 代替」 **。

        ⚠️ ** 为什么标题在列表外面 **——
        ** ** ** `Listy` **没有 `header` 属性**（** 它是虚拟列表 **），
        ** ** ** ** 所以标题**自己渲染**。
      */}
      <div>
        <Typography.Text type="secondary">它将获得</Typography.Text>
        <Listy
          className="mt-2"
          itemRender={(scope: string) => (
            <div className="py-1">
              <Typography.Text>{SCOPE_LABELS[scope] ?? `访问 ${scope}`}</Typography.Text>
            </div>
          )}
          items={scopes}
          rowKey={(scope: string) => scope}
        />
      </div>

      <Space orientation="horizontal" size={8}>
        <Button
          block
          disabled={loading || busy}
          loading={busy}
          onClick={() => {
            void handle(false);
          }}
        >
          拒绝
        </Button>
        <Button
          block
          disabled={loading || busy}
          loading={busy}
          onClick={() => {
            void handle(true);
          }}
          type="primary"
        >
          同意
        </Button>
      </Space>
    </div>
  );
}
