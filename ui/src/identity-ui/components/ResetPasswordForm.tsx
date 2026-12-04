/**
 * 重置密码表单 —— 用邮件链接里的 token 设新密码。
 *
 * ======================================================================
 * 关键安全点
 * ======================================================================
 *
 * ** ① token 是一次性的 **——
 *   ** 用掉就失效 **，** 后端负责 **；
 *   ** 前端只负责「用完就跳走」**。
 *
 * ** ② 链接失效要有明确提示 **——
 *   ** 邮件链接可能几小时后才点 **，
 *   ** 过期了要说清楚 **，** 而不是给一个空表单 **。
 *
 * ** ③ 改完密码要提示「其他设备已登出」**——
 *   ** OWASP：** 密码泄露后要能轮换凭据 **，
 *   ** 改完密码不踢其他设备等于没改 **。
 */

'use client';
import {
  Alert,
  Button,
  Form,
  Input,
  LoadingOverlay,
  Typography,
  useTranslate,
} from '@scholarspace/ui';
import { useCallback, useState } from 'react';

import { validatePassword } from '../validation';
import { authIcon } from './auth-icons';
import { PasswordStrength } from './PasswordStrength';

export interface ResetPasswordFormProps {
  /**
   * 提交新密码。
   *
   * ⚠️ ** 由宿主注入 **——
   *   ** 组件不知道 token 怎么带、接口在哪 **。
   *   ** 返回 `undefined` 表示成功 **，** 返回错误码表示失败 **。
   */
  onSubmit?: (password: string) => Promise<string | undefined>;
  /** token 失效 —— ** 宿主在渲染前就知道的话可以传进来 **。 */
  tokenExpired?: boolean;
  /** 加载中。 */
  loading?: boolean;
}

/**
 * 重置密码表单。
 *
 * @param props the component props
 * @returns the reset-password form markup
 */
export function ResetPasswordForm({
  onSubmit,
  tokenExpired = false,
  loading = false,
}: ResetPasswordFormProps) {
  const t = useTranslate();
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [form] = Form.useForm<{ password?: string; confirmPassword?: string }>();

  const handleSubmit = useCallback(
    async (values: { password?: string; confirmPassword?: string }) => {
      const next = values.password ?? '';

      const validation = validatePassword(next);
      if (!validation.valid) {
        setErrorKey(validation.errorKey);
        return;
      }

      if (values.confirmPassword !== next) {
        setErrorKey('identity.error.passwordMismatch');
        return;
      }

      setErrorKey(undefined);
      setSubmitting(true);
      try {
        const failure = await onSubmit?.(next);
        if (failure) {
          setErrorKey(failure);
          return;
        }
        setDone(true);
      } catch {
        setErrorKey('identity.error.network');
      } finally {
        setSubmitting(false);
      }
    },
    [onSubmit],
  );

  const busy = loading || submitting;

  //  ** token 失效 **——
  //   ** 明确告诉用户 **，** 而不是给一个永远提交失败的表单 **。
  if (tokenExpired) {
    return (
      <Alert
        type="error"
        showIcon
        title={t('identity.error.resetLinkExpired')}
        description={t('identity.hint.resetLinkExpiredHint')}
      />
    );
  }

  //  ** 改完了 **——
  //   ** 告诉用户「其他设备已登出」**。
  if (done) {
    return (
      <div className="id-col">
        <Alert
          type="success"
          showIcon
          title={t('identity.hint.passwordResetDone')}
          description={t('identity.hint.passwordResetDoneHint')}
        />
        <Button
          type="primary"
          block
          className="id-mt-4"
          onClick={() => {
            window.location.href = '/';
          }}
        >
          {t('identity.action.backToSignIn')}
        </Button>
      </div>
    );
  }

  return (
    <LoadingOverlay busy={busy} label={t('identity.state.submitting')}>
      <Form<{ password?: string; confirmPassword?: string }>
        form={form}
        layout="vertical"
        onFinish={handleSubmit}
        requiredMark={false}
      >
        {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

        <Form.Item
          name="password"
          label={t('identity.field.newPassword')}
          rules={[{ required: true, message: t('identity.error.passwordRequired') }]}
        >
          <Input
            password
            prefix={authIcon('lock', 16, 'var(--ant-color-text-tertiary)')}
            value={password}
            onChange={(next) => setPassword(next)}
            placeholder={t('identity.field.passwordPlaceholder')}
            autoComplete="new-password"
          />
        </Form.Item>

        {/* 强度条 —— 注册/重置密码时才有意义 */}
        <Form.Item noStyle shouldUpdate={(prev, next) => prev.password !== next.password}>
          {({ getFieldValue }) => (
            <PasswordStrength
              value={(getFieldValue('password') as string | undefined) ?? ''}
              labels={{
                weak: t('identity.strength.weak'),
                fair: t('identity.strength.fair'),
                strong: t('identity.strength.strong'),
                veryStrong: t('identity.strength.veryStrong'),
              }}
              hint={t('identity.strength.hint')}
              className="id-mb-4"
            />
          )}
        </Form.Item>

        <Form.Item
          name="confirmPassword"
          label={t('identity.field.confirmPassword')}
          dependencies={['password']}
          rules={[
            ({ getFieldValue }) => ({
              validator(_rule: unknown, value: string | undefined) {
                if (!value || getFieldValue('password') === value) return Promise.resolve();
                return Promise.reject(new Error(t('identity.error.passwordMismatch')));
              },
            }),
          ]}
        >
          <Input
            password
            value={confirmPassword}
            onChange={(next) => setConfirmPassword(next)}
            autoComplete="new-password"
          />
        </Form.Item>

        <Typography.Paragraph className="id-paragraph-sm ss-text-tertiary">
          {t('identity.hint.resetInvalidatesSessions')}
        </Typography.Paragraph>

        <Button type="primary" htmlType="submit" block loading={busy}>
          {t('identity.action.resetPassword')}
        </Button>
      </Form>
    </LoadingOverlay>
  );
}
