/**
 * 注册表单 —— 支持邮箱密码、短信、第三方三种方式。
 *
 * ⚠️ **关键场景：微信注册没有邮箱**。
 *
 *   微信开放平台的 `sns/userinfo` 不返回邮箱 ——
 *   所以微信注册的用户必须**补一个邮箱并验证**。
 *
 *   本组件用一个 `requiresEmail` 状态表达这个流程：
 *     ① 第三方注册 → 后端返回 pending（要求补邮箱）
 *     ② 前端切到「补邮箱」步骤
 *     ③ 用户填邮箱 → 收验证码 → 验证 → 完成
 *
 *   这正是「邮箱必绑」Policy 在前端的表现。
 */

'use client';
import {
  Alert,
  Button,
  Form,
  LoadingOverlay,
  Space,
  Steps,
  Typography,
  useTranslate,
} from '@scholarspace/ui';
import { useCallback, useState } from 'react';

import {
  type SignInFormValues,
  type SignInMethod,
  validateEmail,
  validateSignUpForm,
} from '../validation';
import { AuthSwitchLink } from './AuthSwitchLink';
import { authIcon } from './auth-icons';
import { FormInput } from './FormInput';
import { PasswordStrength } from './PasswordStrength';
import { SocialButtons } from './SocialButtons';

export interface SignUpFormProps {
  /**
   * 提交回调。
   *
   * ⚠️ 返回值语义：
   *   · `undefined` —— 成功
   *   · `{ code: string }` —— 失败（code 是 i18n key）
   *   · `{ pendingEmail: true }` —— 需要补邮箱（第三方注册场景）
   */
  onSubmit?: (
    method: SignInMethod,
    values: SignInFormValues,
  ) => Promise<{ code?: string; pendingEmail?: boolean } | undefined>;
  /** 切换到登录。 */
  onSwitchToSignIn?: () => void;
  /** 第三方注册回调。 */
  /**
   * 第三方注册回调。
   *
   * ⚠️ **可以是 async **——
   *   ** 第三方登录要先「取授权地址」再跳 **，
   *   ** 而取地址是个网络请求 **。
   *   ** 返回值：成功返回 undefined，失败返回错误码（i18n key）**。
   */
  onThirdParty?:
    | ((method: 'wechat' | 'google' | 'github') => undefined | Promise<string | undefined>)
    | undefined;
  /** 发送邮箱验证码。 */
  onSendEmailCode?: (email: string) => Promise<void>;
  /** 初始方式。 */
  defaultMethod?: SignInMethod;
  /** 加载中。 */
  loading?: boolean;
}

/** 注册步骤。 */
type Step = 'credentials' | 'bind-email';

export function SignUpForm({
  onSubmit,
  onSwitchToSignIn,
  onThirdParty,
  onSendEmailCode,
  defaultMethod = 'email',
  loading = false,
}: SignUpFormProps) {
  const t = useTranslate();
  // ⚠️ 注册页不做「方式切换」—— 注册方式由入口决定（邮箱注册页 / 微信注册页）。
  //    所以 method 只读，不提供 setter。
  const [method] = useState<SignInMethod>(defaultMethod);
  const [step, setStep] = useState<Step>('credentials');
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [codeSent, setCodeSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form] = Form.useForm<SignInFormValues & { confirmPassword?: string }>();

  const handleSubmit = useCallback(
    async (values: SignInFormValues & { confirmPassword?: string }) => {
      const validation = validateSignUpForm(method, values);
      if (!validation.valid) {
        setErrorKey(validation.errorKey);
        return;
      }

      setErrorKey(undefined);
      setSubmitting(true);

      try {
        const result = await onSubmit?.(method, values);

        if (result?.code) {
          setErrorKey(result.code);
          return;
        }

        // ⚠️ 后端说「需要补邮箱」→ 切到补邮箱步骤
        if (result?.pendingEmail) {
          setStep('bind-email');
        }
      } catch {
        setErrorKey('identity.error.network');
      } finally {
        setSubmitting(false);
      }
    },
    [method, onSubmit],
  );

  const handleSendCode = useCallback(async () => {
    const email = form.getFieldValue('email');
    const validation = validateEmail(email ?? '');
    if (!validation.valid) {
      setErrorKey(validation.errorKey);
      return;
    }

    try {
      await onSendEmailCode?.(email);
      setCodeSent(true);
    } catch {
      setErrorKey('identity.error.network');
    }
  }, [form, onSendEmailCode]);

  const busy = loading || submitting;

  /**
   * 第三方注册的点击处理。
   *
   * ⚠️ **跟登录页同一套逻辑 **——
   *   ** 先取授权地址 **，
   *   ** 期间按钮显示 loading **，
   *   ** 失败显示错误码 **。
   */
  const [socialBusy, setSocialBusy] = useState<string | undefined>(undefined);

  const handleThirdParty = useCallback(
    async (method: 'wechat' | 'google' | 'github') => {
      if (!onThirdParty) return;

      setErrorKey(undefined);
      setSocialBusy(method);

      try {
        const failure = await onThirdParty(method);
        if (failure) setErrorKey(failure);
      } catch {
        setErrorKey('identity.error.network');
      } finally {
        setSocialBusy(undefined);
      }
    },
    [onThirdParty],
  );

  return (
    <Space orientation="vertical" size="middle" className="id-full">
      {step === 'bind-email' ? (
        <Steps
          current={1}
          size="small"
          items={[{ title: t('identity.tab.signUp') }, { title: t('identity.hint.emailRequired') }]}
        />
      ) : null}

      <Alert
        type="info"
        showIcon
        title={t('identity.hint.emailRequired')}
        description={t('identity.hint.emailRequiredDescription')}
      />

      {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

      <LoadingOverlay busy={busy} label={t('identity.state.submitting')}>
        <Form<SignInFormValues & { confirmPassword?: string }>
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          requiredMark={false}
        >
          {step === 'bind-email' ? (
            <>
              <Form.Item
                name="email"
                label={t('identity.field.email')}
                rules={[{ required: true, message: t('identity.error.emailRequired') }]}
              >
                <FormInput
                  prefix={authIcon('mail', 16, 'var(--ant-color-text-tertiary)')}
                  placeholder={t('identity.field.emailPlaceholder')}
                />
              </Form.Item>

              <Form.Item name="code" label={t('identity.field.code')}>
                <Space.Compact className="id-form-compact">
                  <FormInput placeholder={t('identity.field.codePlaceholder')} />
                  <Button onClick={handleSendCode} disabled={codeSent}>
                    {codeSent
                      ? t('identity.action.resendCode', { seconds: 60 })
                      : t('identity.action.sendCode')}
                  </Button>
                </Space.Compact>
              </Form.Item>
            </>
          ) : (
            <>
              {method === 'email' ? (
                <>
                  <Form.Item
                    name="email"
                    label={t('identity.field.email')}
                    rules={[{ required: true, message: t('identity.error.emailRequired') }]}
                  >
                    <FormInput
                      prefix={authIcon('mail', 16, 'var(--ant-color-text-tertiary)')}
                      placeholder={t('identity.field.emailPlaceholder')}
                      autoComplete="email"
                    />
                  </Form.Item>

                  <Form.Item
                    name="password"
                    label={t('identity.field.password')}
                    rules={[{ required: true, message: t('identity.error.passwordRequired') }]}
                  >
                    <FormInput
                      password
                      prefix={authIcon('lock', 16, 'var(--ant-color-text-tertiary)')}
                      placeholder={t('identity.field.passwordPlaceholder')}
                      autoComplete="new-password"
                    />
                  </Form.Item>

                  {/**
                   *  ** 密码强度条 **——
                   *  ** 只在注册页出现 **——
                   *  ** 登录时用户不是在选新密码 **，** 出现强度条是噪音 **。
                   *
                   *  ** 规则是 NIST SP 800-63B 那一套 **——
                   *  ** 长度 + 常见密码黑名单 **，** 不是字符组成 **。
                   */}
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
                    label={t('identity.field.password')}
                    dependencies={['password']}
                    rules={[
                      ({ getFieldValue }) => ({
                        validator(_rule: unknown, value: string | undefined) {
                          if (!value || getFieldValue('password') === value)
                            return Promise.resolve();
                          return Promise.reject(new Error(t('identity.error.credentialsInvalid')));
                        },
                      }),
                    ]}
                  >
                    <FormInput
                      password
                      prefix={authIcon('lock', 16, 'var(--ant-color-text-tertiary)')}
                      autoComplete="new-password"
                    />
                  </Form.Item>
                </>
              ) : null}

              <Form.Item
                name="displayName"
                label={t('identity.field.displayName')}
                rules={[{ required: false }]}
              >
                <FormInput placeholder={t('identity.field.displayNamePlaceholder')} />
              </Form.Item>
            </>
          )}

          <Form.Item>
            <Button type="primary" htmlType="submit" block loading={busy}>
              {step === 'bind-email' ? t('identity.action.sendCode') : t('identity.action.signUp')}
            </Button>
          </Form.Item>
        </Form>
      </LoadingOverlay>

      {step === 'credentials' && onThirdParty ? (
        <SocialButtons
          items={[
            {
              key: 'wechat',
              label: t('identity.action.wechat'),
              icon: authIcon('wechat'),
              brand: 'wechat',
              onClick: () => void handleThirdParty('wechat'),
              disabled: socialBusy !== undefined,
              loading: socialBusy === 'wechat',
            },
            {
              key: 'google',
              label: t('identity.action.google'),
              icon: authIcon('google'),
              brand: 'google',
              onClick: () => void handleThirdParty('google'),
              disabled: socialBusy !== undefined,
              loading: socialBusy === 'google',
            },
            {
              key: 'github',
              label: t('identity.action.github'),
              icon: authIcon('github'),
              brand: 'github',
              onClick: () => void handleThirdParty('github'),
              disabled: socialBusy !== undefined,
              loading: socialBusy === 'github',
            },
          ]}
        />
      ) : null}

      {onSwitchToSignIn ? (
        <div className="id-form-link-row">
          <AuthSwitchLink onClick={onSwitchToSignIn}>
            {t('identity.action.switchToSignIn')}
          </AuthSwitchLink>
        </div>
      ) : null}

      <Typography.Text type="secondary" className="id-text-xs">
        {t('identity.hint.agreeToTerms')}
      </Typography.Text>
    </Space>
  );
}
