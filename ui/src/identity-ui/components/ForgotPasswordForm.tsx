/**
 * 找回密码表单 —— 发重置链接到邮箱。
 *
 * ======================================================================
 * 为什么走邮件不走短信
 * ======================================================================
 *
 * - ** 邮件是账号的锚点 **——
 *   ** 忘了密码 **，** 通常也忘了邮箱 **，
 *   ** 但至少邮箱是当初注册时填的 **；
 * - ** 短信贵且会被拦截 **——
 *   ** 而且没有主手机号的用户就用不了 **；
 * - ** 链接可以点 **——
 *   ** 短信里塞链接用户得手动复制 **。
 *
 * ======================================================================
 * 关键安全点：成功提示不暴露账号是否存在
 * ======================================================================
 *
 * ** OWASP 明确要求 **——
 *   ** 统一回「若该邮箱已注册，重置链接已发出」**，
 *   ** 不管这个邮箱到底存不存在 **。
 *
 * ** 否则攻击者可以用它枚举注册过的邮箱 **。
 */

'use client';
import { Alert, Button, Form, LoadingOverlay, useTranslate } from '@scholarspace/ui';
import { useCallback, useState } from 'react';

import { validateEmail } from '../validation';
import { AuthSwitchLink } from './AuthSwitchLink';
import { authIcon } from './auth-icons';
import { FormInput } from './FormInput';

export interface ForgotPasswordFormProps {
  /**
   * 发送重置链接。
   *
   * ⚠️ ** 由宿主注入 **——
   *   ** 组件不知道后端地址 **。
   *   ** 返回 `undefined` 表示成功 **，** 返回错误码表示失败 **。
   */
  onSubmit?: (email: string) => Promise<string | undefined>;
  /** 返回登录。 */
  onBack?: (() => void) | undefined;
  /** 加载中。 */
  loading?: boolean;
}

/**
 * 找回密码表单。
 *
 * @param props the component props
 * @returns the forgot-password form markup
 */
export function ForgotPasswordForm({ onSubmit, onBack, loading = false }: ForgotPasswordFormProps) {
  const t = useTranslate();
  const [email, setEmail] = useState('');
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [sent, setSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form] = Form.useForm<{ email?: string }>();

  const handleSubmit = useCallback(
    async (values: { email?: string }) => {
      const target = (values.email ?? '').trim();

      //  ** 前端先验格式 **——
      //   ** 格式不对就没必要打后端 **。
      const validation = validateEmail(target);
      if (!validation.valid) {
        setErrorKey(validation.errorKey);
        return;
      }

      setErrorKey(undefined);
      setSubmitting(true);
      try {
        const failure = await onSubmit?.(target);
        if (failure) {
          setErrorKey(failure);
          return;
        }
        //  ** 成功 **——
        //   ** 不管后端说这个邮箱存不存在 **，
        //   ** 我们都显示同一句话 **。
        setSent(true);
      } catch {
        setErrorKey('identity.error.network');
      } finally {
        setSubmitting(false);
      }
    },
    [onSubmit],
  );

  const busy = loading || submitting;

  //  ** 已发送 **——
  //   ** 换一套界面 **，** 告诉用户「去查邮件」**。
  if (sent) {
    return (
      <div className="id-col">
        <Alert
          type="success"
          showIcon
          title={t('identity.hint.resetLinkSent')}
          description={t('identity.hint.resetLinkSentHint')}
        />

        {onBack ? (
          <div className="id-form-link-row">
            <AuthSwitchLink onClick={onBack}>{t('identity.action.backToSignIn')}</AuthSwitchLink>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <LoadingOverlay busy={busy} label={t('identity.state.submitting')}>
      <Form<{ email?: string }>
        form={form}
        layout="vertical"
        onFinish={handleSubmit}
        requiredMark={false}
      >
        {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

        <Form.Item
          name="email"
          label={t('identity.field.email')}
          rules={[{ required: true, message: t('identity.error.emailRequired') }]}
        >
          <FormInput
            prefix={authIcon('mail', 16, 'var(--ant-color-text-tertiary)')}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder={t('identity.field.emailPlaceholder')}
            autoComplete="email"
            inputMode="email"
          />
        </Form.Item>

        <Button type="primary" htmlType="submit" block loading={busy}>
          {t('identity.action.sendResetLink')}
        </Button>

        {onBack ? (
          <div className="id-form-link-row id-form-link-row--tight">
            <AuthSwitchLink onClick={onBack}>{t('identity.action.backToSignIn')}</AuthSwitchLink>
          </div>
        ) : null}
      </Form>
    </LoadingOverlay>
  );
}
