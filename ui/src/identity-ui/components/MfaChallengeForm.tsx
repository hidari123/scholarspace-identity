/**
 * MFA 挑战表单 —— ** 登录的第二道 **。
 *
 * ======================================================================
 * 为什么要有这个
 * ======================================================================
 *
 * ** 密码对了 **不等于** 登录成功 **——
 * ** ** 开了二次验证的用户 **还要再验一道 **。
 *
 * ** ⇒ 登录时后端不给会话 **，** 改发一个挑战 **，
 * ** ** 这里把挑战走完 **，** 才换到正式会话 **。
 *
 * ======================================================================
 * ⚠️ 为什么通行密钥排第一
 * ======================================================================
 *
 * ** WebAuthn Level 3 是 W3C Recommendation **——
 * ** ** 而且它**抗钓鱼** **（** 绑定了域名 **）。
 *
 * ** ⇒ 通行密钥排第一，** TOTP 是「兼容性兜底」**。
 */

'use client';

import { Alert, Button, Space, Typography } from '@scholarspace/ui';
import { useCallback, useEffect, useState } from 'react';

import { OtpInput } from './OtpInput';
import { PasskeyButton } from './PasskeyButton';

export interface MfaChallengeFormProps {
  /** 用户已启用的方式 —— ** `webauthn` / `totp` **。 */
  methods: string[];

  /** 验证回调 —— ** 成功返回 `undefined`，** 失败返回错误 key **。 */
  onVerify: (
    method: 'webauthn' | 'totp',
    payload: { code?: string; credential?: unknown },
  ) => Promise<string | undefined>;

  /** 取消（回登录页）。 */
  onCancel?: () => void;

  /** 加载中。 */
  loading?: boolean | undefined;
}

/**
 * MFA 挑战表单。
 *
 * @param props 组件属性
 * @returns 渲染结果
 */
export function MfaChallengeForm({
  methods,
  onVerify,
  onCancel,
  loading = false,
}: MfaChallengeFormProps) {
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | undefined>(undefined);
  const [busy, setBusy] = useState(false);

  const hasWebauthn = methods.includes('webauthn');
  const hasTotp = methods.includes('totp');

  //  ** ⚠️ 默认选通行密钥 **——
  //   ** ** 它抗钓鱼，** 应该是首选 **。
  const [method, setMethod] = useState<'webauthn' | 'totp'>(hasWebauthn ? 'webauthn' : 'totp');

  useEffect(() => {
    if (!hasWebauthn && hasTotp) {
      setMethod('totp');
    }
  }, [hasTotp, hasWebauthn]);

  const handleVerify = useCallback(async () => {
    setBusy(true);
    setError(undefined);
    try {
      const key = await onVerify(method, { code });
      if (key) {
        setError(key);
      }
    } finally {
      setBusy(false);
    }
  }, [code, method, onVerify]);

  return (
    <div className="flex flex-col gap-4">
      <div>
        <Typography.Title level={5}>二次验证</Typography.Title>
        <Typography.Text type="secondary">你的账号开了额外保护，请再验证一次。</Typography.Text>
      </div>

      {error ? (
        <Alert
          title={error}
          type="error"
          //  ** ⚠️ AntD 6 的 `message` 改成了 `title` **。
        />
      ) : null}

      {hasWebauthn ? (
        <PasskeyButton
          disabled={loading || busy}
          label="用通行密钥验证"
          loading={busy && method === 'webauthn'}
          onClick={() => {
            setMethod('webauthn');
          }}
        />
      ) : null}

      {hasTotp ? (
        <div className="flex flex-col gap-3">
          <Typography.Text type="secondary">
            {hasWebauthn ? '或者用验证器 App 的 6 位码' : '输入验证器 App 上的 6 位码'}
          </Typography.Text>
          <OtpInput
            ariaLabel="二次验证码"
            autoFocus={!hasWebauthn}
            disabled={loading || busy}
            onChange={setCode}
            value={code}
          />
          <Button
            block
            disabled={loading || busy || code.length < 6}
            loading={busy}
            onClick={() => {
              void handleVerify();
            }}
            type="primary"
          >
            验证
          </Button>
        </div>
      ) : null}

      {onCancel ? (
        <Space orientation="horizontal" size={8}>
          <Button disabled={loading || busy} onClick={onCancel} type="link">
            返回
          </Button>
        </Space>
      ) : null}
    </div>
  );
}
