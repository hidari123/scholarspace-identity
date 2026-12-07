'use client';

/**
 * 管理面板 —— ** 四种权限各归其位 **。
 *
 * ======================================================================
 * ⚠️ 四种权限各归其位
 * ======================================================================
 *
 * | 干什么 | 数据从哪来 | 为什么 |
 * |---|---|---|
 * | ** 管账号 ** | ** identity ** | ** ** ** 账号**是「你是谁」** |
 * | ** 查审计 ** | ** identity ** | ** ** ** 安全事件**是身份侧的事实 ** |
 * | ** 查同意记录 ** | ** identity ** | ** ** ** 同意**是「你允许了什么」** |
 * | ** 管角色 ** | ** auth **（** 组装仓 **）** | ** ADR-0017 **——** ** 角色**是「你能做什么」** |
 *
 * ** ⇒ ** 前三块**一个服务 **，** ** 最后一块**另一个服务 **——
 * ** ** ** 但**界面**是**一块 **。
 *
 * ======================================================================
 * ⚠️ ⚠️ 为什么「管角色」只做「查」
 * ======================================================================
 *
 * ** 发角色**要**目标用户**、**角色**、**原因**——
 * ** ** ** ** 那是**另一个服务**的**写操作 **，
 * ** ** * * ** ** 骨架阶段**先**把「查」打通 **——
 * ** ** * * ** ** 「写」等 identity 那边**三块**都稳了再补 **。
 *
 * ======================================================================
 * ⚠️ 为什么整个面板用 `SiteShell`
 * ======================================================================
 *
 * ** 用户的要求 **——
 *   「我就是要保证每个页面的整体ui是相同的呀」。
 *
 * ** ⇒ ** 顶栏、用户菜单、页脚**全走 `packages/ui` **——
 * ** ** ** ** 跟其它站**一模一样 **。
 */

import {
  Alert,
  Card,
  Col,
  getSiteConfig,
  PageContainer,
  Row,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
} from '@scholarspace/ui';
import { useQuery } from '@tanstack/react-query';
import * as React from 'react';

import {
  type AdminAuditEvent,
  type AdminConsent,
  type AdminUser,
  fetchAudit,
  fetchConsents,
  fetchUsers,
} from '../api/admin';

/**
 * 四种权限 —— ** 各归其位 **。
 *
 * ⚠️ ** `source` **说清楚**「这块在哪个仓」**——
 * ** ** ** ** 前端**要能一眼看出**「谁管谁」**。
 */
const PERMISSIONS = [
  {
    key: 'users',
    title: '管账号',
    description: '谁能进、谁被停用了',
    source: 'identity',
  },
  {
    key: 'roles',
    title: '管角色',
    description: '谁能做什么',
    source: 'auth',
  },
  {
    key: 'audit',
    title: '查审计',
    description: '账号最近发生了什么',
    source: 'identity',
  },
  {
    key: 'consents',
    title: '查同意记录',
    description: '用户让哪个站知道我是谁',
    source: 'identity',
  },
] as const;

/**
 * 时间戳格式化成能看的。
 *
 * @param value ISO 字符串
 * @returns 本地时间
 */
function formatTime(value: string): string {
  if (!value) {
    return '-';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString('zh-CN', { hour12: false });
}

/**
 * 账号表格的列。
 */
const userColumns = [
  { title: '邮箱', dataIndex: 'email', key: 'email' },
  { title: '昵称', dataIndex: 'display_name', key: 'display_name' },
  {
    title: '邮箱验证',
    dataIndex: 'email_verified',
    key: 'email_verified',
    render: (value: boolean) => (
      <Tag color={value ? 'success' : 'warning'}>
        {value ? '已验证' : '未验证'}
      </Tag>
    ),
  },
  {
    title: '账号状态',
    dataIndex: 'is_active',
    key: 'is_active',
    render: (value: boolean) => (
      <Tag color={value ? 'success' : 'error'}>{value ? '活跃' : '已停用'}</Tag>
    ),
  },
  {
    title: '注册时间',
    dataIndex: 'created_at',
    key: 'created_at',
    render: (value: string) => formatTime(value),
  },
];

/**
 * 审计表格的列。
 */
const auditColumns = [
  { title: '时间', dataIndex: 'occurred_at', key: 'occurred_at', render: (v: string) => formatTime(v) },
  { title: '类型', dataIndex: 'event_type', key: 'event_type' },
  { title: '账号', dataIndex: 'account', key: 'account' },
  { title: '来源 IP', dataIndex: 'ip', key: 'ip' },
  { title: '原因', dataIndex: 'reason', key: 'reason' },
];

/**
 * 同意记录表格的列。
 */
const consentColumns = [
  { title: '站点', dataIndex: 'client_id', key: 'client_id' },
  { title: '用户', dataIndex: 'user_id', key: 'user_id' },
  {
    title: '同意的范围',
    dataIndex: 'scopes',
    key: 'scopes',
    render: (scopes: string[]) => (
      <Space orientation="horizontal" size={[4, 4]}>
        {scopes.map((scope) => (
          <Tag key={scope}>{scope}</Tag>
        ))}
      </Space>
    ),
  },
  {
    title: '同意时间',
    dataIndex: 'granted_at',
    key: 'granted_at',
    render: (v: string) => formatTime(v),
  },
  {
    title: '状态',
    dataIndex: 'revoked_at',
    key: 'revoked_at',
    render: (v: string) => (v ? <Tag color="error">已撤回</Tag> : <Tag color="success">生效中</Tag>),
  },
];

/**
 * 管理面板。
 *
 * @returns 渲染结果
 */
export function AdminPanelScreen() {
  const [activeTab, setActiveTab] = React.useState('users');

  const usersQuery = useQuery({
    queryKey: ['admin', 'users'],
    queryFn: () => fetchUsers(),
    retry: false,
  });

  const auditQuery = useQuery({
    queryKey: ['admin', 'audit'],
    queryFn: () => fetchAudit(),
    retry: false,
  });

  const consentsQuery = useQuery({
    queryKey: ['admin', 'consents'],
    queryFn: () => fetchConsents(),
    retry: false,
  });

  const site = getSiteConfig('identity');

  const unauthorized =
    usersQuery.error?.message === '未登录' ||
    (usersQuery.error as { status?: number } | null)?.status === 401;

  const users = (usersQuery.data ?? []) as AdminUser[];
  const audit = auditQuery.data;
  const consents = consentsQuery.data;

  const errorMessage =
    (usersQuery.error as Error | null)?.message ??
    (auditQuery.error as Error | null)?.message ??
    (consentsQuery.error as Error | null)?.message;

  return (
    <PageContainer
      title="管理面板"
      description="四种权限各归其位 —— 账号、审计、同意记录在 identity，角色在组装仓。"
      contentWidth="fixed"
    >
      {unauthorized ? (
        <Alert type="warning" title="请先登录" description="管理面板需要先登录身份站。" />
      ) : (
        <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
          {errorMessage ? (
            <Alert type="error" title="加载失败" description={errorMessage} />
          ) : null}

          <Row gutter={[16, 16]}>
            {PERMISSIONS.map((permission) => (
              <Col key={permission.key} xs={24} sm={12} lg={6}>
                <Card variant="surface" title={permission.title}>
                  <Typography.Text type="secondary">
                    {permission.description}
                  </Typography.Text>
                  <div>
                    <Tag color={permission.source === 'auth' ? 'purple' : 'blue'}>
                      {permission.source === 'auth' ? '组装仓' : 'identity'}
                    </Tag>
                  </div>
                </Card>
              </Col>
            ))}
          </Row>

          <Space orientation="horizontal" size="middle">
            <Statistic title="账号总数" value={users.length} />
            <Statistic title="安全事件" value={audit?.total ?? 0} />
            <Statistic title="同意记录" value={consents?.total ?? 0} />
          </Space>

          <Tabs
            activeKey={activeTab}
            onChange={setActiveTab}
            items={[
              {
                key: 'users',
                label: '账号',
                children: (
                  <Table<AdminUser>
                    rowKey="user_id"
                    columns={userColumns}
                    dataSource={users}
                    loading={usersQuery.isLoading}
                    pagination={false}
                  />
                ),
              },
              {
                key: 'audit',
                label: '审计',
                children: (
                  <Table<AdminAuditEvent>
                    rowKey="event_id"
                    columns={auditColumns}
                    dataSource={audit?.items ?? []}
                    loading={auditQuery.isLoading}
                    pagination={false}
                  />
                ),
              },
              {
                key: 'consents',
                label: '同意记录',
                children: (
                  <Table<AdminConsent>
                    rowKey={(row) => `${row.client_id}:${row.user_id}`}
                    columns={consentColumns}
                    dataSource={consents?.items ?? []}
                    loading={consentsQuery.isLoading}
                    pagination={false}
                  />
                ),
              },
            ]}
          />

          <Typography.Text type="secondary">
            「管角色」在组装仓 —— 骨架阶段先打通「查」，「写」等 identity 这三块都稳了再补。
          </Typography.Text>
        </Space>
      )}

      {/* ** 站点配置 **——** ** 声明一下**「这个壳是哪个站的」**。 */}
      <span hidden data-site={site?.id} />
    </PageContainer>
  );
}
