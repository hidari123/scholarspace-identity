/**
 * 登录表单 —— 邮箱密码 / 短信 / 通行密钥 / 第三方。
 *
 * ⚠️ 设计原则：
 *   · **组件不含业务逻辑** —— 校验规则在 `validation.ts`（纯函数，可测）
 *   · **API 调用由宿主注入** —— 本包是「可复用组件」，不该绑死后端
 *   · **文案从 i18n 来** —— 用 `useTranslate()`，不硬编码
 */

'use client';
import {
  Alert,
  Button,
  Checkbox,
  AntdDivider as Divider,
  Form,
  LoadingOverlay,
  Space,
  Tabs,
  useTranslate,
} from '@scholarspace/ui';
import { useCallback, useState } from 'react';

import { type SignInFormValues, type SignInMethod, validateSignInForm } from '../validation';
import { AuthSwitchLink } from './AuthSwitchLink';
import { authIcon } from './auth-icons';
import { FormInput } from './FormInput';
import { type SocialButtonItem, SocialButtons } from './SocialButtons';

export interface SignInFormProps {
  /**
   * 提交回调。
   *
   * ⚠️ 由宿主注入 —— 本包不绑死后端地址与协议。
   * 返回值：成功返回 undefined，失败返回错误码（i18n key）。
   */
  onSubmit?: (method: SignInMethod, values: SignInFormValues) => Promise<string | undefined>;
  /** 切换到注册。 */
  onSwitchToSignUp?: () => void;
  /**
   * 「忘记密码」的点击回调。
   *
   * ⚠️ **为什么不用 `<a href>`** ——
   *   ** 之前写的是 `href="#forgot-password"` **，
   *   ** 那只是个锚点，** 点什么都没有发生 **——
   *   ** 而 `/forgot-password` 这个路由是真实存在的 **。
   *   ** 路由由宿主决定 **（** 本包不绑死路径 **）。
   */
  onForgotPassword?: (() => void) | undefined;
  /**
   * 第三方登录回调（method → 跳转或弹窗）。
   *
   * ⚠️ **可以是 async **——
   *   ** 第三方登录要先「取授权地址」再跳 **，
   *   ** 而取地址是个网络请求 **。
   *   ** 返回值：成功返回 undefined，失败返回错误码（i18n key）**。
   */
  onThirdParty?:
    | ((method: 'wechat' | 'google' | 'github') => undefined | Promise<string | undefined>)
    | undefined;
  /** 通行密钥登录回调。 */
  onPasskey?: (() => void) | undefined;
  /** 初始方式。 */
  defaultMethod?: SignInMethod;
  /** 加载中。 */
  loading?: boolean;
  /**
   * 是否显示「在此设备上保持登录」。
   *
   * ⚠️ **默认 true** —— 学术场景一天登录多次，减少摩擦。
   */
  showRememberMe?: boolean;
  /** 「保持登录」的默认值。 */
  rememberMeDefault?: boolean;
}

/**
 * 登录表单。
 *
 * @param props the component props
 * @returns the sign-in form markup
 */
export function SignInForm({
  onSubmit,
  onSwitchToSignUp,
  onForgotPassword,
  onThirdParty,
  onPasskey,
  defaultMethod = 'email',
  loading = false,
  showRememberMe = true,
  rememberMeDefault = true,
}: SignInFormProps) {
  const t = useTranslate();
  const [method, setMethod] = useState<SignInMethod>(defaultMethod);
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [rememberMe, setRememberMe] = useState(rememberMeDefault);
  const [form] = Form.useForm<SignInFormValues>();

  const handleSubmit = useCallback(
    async (values: SignInFormValues) => {
      // ① 前端校验 —— 即时反馈
      const validation = validateSignInForm(method, values);
      if (!validation.valid) {
        setErrorKey(validation.errorKey);
        return;
      }

      setErrorKey(undefined);
      setSubmitting(true);

      try {
        // ② 交给宿主 —— 本包不关心后端细节
        const failure = await onSubmit?.(method, values);
        if (failure) setErrorKey(failure);
      } catch {
        // ⚠️ 不记 error —— 生产环境不该把原始异常挂到用户界面上，
        //    统一给一个可操作的提示，具体原因交给日志/监控。
        setErrorKey('identity.error.network');
      } finally {
        setSubmitting(false);
      }
    },
    [method, onSubmit],
  );

  const busy = loading || submitting;

  /**
   * 第三方登录的点击处理。
   *
   * ⚠️ **为什么要自己包一层**——
   *   ** 第三方登录要先「取授权地址」再跳 **，
   *   ** 而取地址是个网络请求 **，
   *   ** 所以要 loading 态和错误提示 **。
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

  /** 第三方 / 通行密钥按钮 —— 顺序是设计的一部分。 */
  const socialItems: SocialButtonItem[] = [];

  if (onPasskey) {
    socialItems.push({
      key: 'passkey',
      label: t('identity.action.passkey'),
      icon: authIcon('passkey'),
      onClick: onPasskey,
    });
  }

  if (onThirdParty) {
    socialItems.push(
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
    );
  }

  return (
    <LoadingOverlay busy={busy} label={t('identity.state.submitting')}>
      <Form<SignInFormValues>
        form={form}
        layout="vertical"
        onFinish={handleSubmit}
        requiredMark={false}
      >
        <Tabs
          activeKey={method === 'email' ? 'email' : 'sms'}
          onChange={(key) => {
            setMethod(key as SignInMethod);
            setErrorKey(undefined);
          }}
          items={[
            { key: 'email', label: t('identity.tab.signIn') },
            { key: 'sms', label: t('identity.field.phone') },
          ]}
        />

        {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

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
                inputMode="email"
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
                autoComplete="current-password"
              />
            </Form.Item>
          </>
        ) : (
          <>
            <Form.Item
              name="phone"
              label={t('identity.field.phone')}
              rules={[{ required: true, message: t('identity.error.phoneRequired') }]}
            >
              <FormInput
                prefix={authIcon('phone', 16, 'var(--ant-color-text-tertiary)')}
                placeholder={t('identity.field.phonePlaceholder')}
                autoComplete="tel"
                inputMode="tel"
              />
            </Form.Item>

            <Form.Item name="code" label={t('identity.field.code')}>
              <Space.Compact className="id-form-compact">
                <FormInput
                  placeholder={t('identity.field.codePlaceholder')}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                />
                <Button>{t('identity.action.sendCode')}</Button>
              </Space.Compact>
            </Form.Item>
          </>
        )}

        {/**
         *  「保持登录」+「忘记密码」 **——** 一行两栏 **。
         *  ** 忘了密码的人必须一眼看到入口 **——
         *  ** 否则用户只能去联系客服 **。
         */}
        <div className="id-form-meta">
          {showRememberMe ? (
            <Checkbox
              checked={rememberMe}
              onChange={(checked) => setRememberMe(checked)}
              label={t('identity.action.rememberMe')}
            />
          ) : (
            <span />
          )}
          <button
            type="button"
            className="id-text-link"
            onClick={onForgotPassword}
            //  ** 键盘可达 **——** `a` 标签没有 href 时不是链接 **。
            //  ** `button` 才是 **。
          >
            {t('identity.action.forgotPassword')}
          </button>
        </div>

        <Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            {t('identity.action.signIn')}
          </Button>
        </Form.Item>

        {socialItems.length > 0 ? (
          <>
            <Divider plain>{t('identity.divider.or')}</Divider>
            <SocialButtons items={socialItems} />
          </>
        ) : null}

        {onSwitchToSignUp ? (
          <div className="id-form-link-row">
            <AuthSwitchLink onClick={onSwitchToSignUp}>
              {t('identity.action.switchToSignUp')}
            </AuthSwitchLink>
          </div>
        ) : null}
      </Form>
    </LoadingOverlay>
  );
}
