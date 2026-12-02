/**
 * 二次验证表单 —— MFA / 短信验证码校验。
 *
 * ======================================================================
 * 为什么是「同页第二屏」而不是新页面
 * ======================================================================
 *
 * ** 用户已经在登录流程里了 **——
 *   ** 突然跳一个页 **，
 *   ** 用户会以为「我操作错了」**，** 然后后退 **，
 *   ** 反而把已输的密码丢了 **。
 *
 * ** 所以 MFA 是同一个页面里的第二屏 **——
 *   ** 宿主用 state 切换 **，** URL 不变 **。
 *
 * ======================================================================
 * 支持的验证方式
 * ======================================================================
 *
 * - ** TOTP（身份验证器 App）** —— ** 首选 **，** 不花钱、不被拦截 **；
 * - ** 短信验证码 ** —— ** 备选 **，** 国内手机号用户友好 **。
 */

'use client';
import { Alert, Button, Typography, useTranslate } from '@scholarspace/ui';
import { useCallback, useEffect, useState } from 'react';

import { OtpInput } from './OtpInput';

export interface OtpVerifyFormProps {
  /**
   * 校验回调。
   *
   * ⚠️ ** 由宿主注入 **——
   *   ** 组件不知道验证码发到哪、怎么验 **。
   *   ** 返回 `undefined` 表示成功 **，** 返回错误码表示失败 **。
   */
  onVerify?: (code: string) => Promise<string | undefined>;
  /** 重新发送 —— ** 返回倒计时秒数 **，** 0 表示不能重发 **。 */
  onResend?: () => Promise<number | undefined>;
  /** 换个方式验证。 */
  onSwitchMethod?: (() => void) | undefined;
  /** 返回上一步。 */
  onBack?: (() => void) | undefined;
  /** 目的地提示 —— ** 例如「我们向 +86 138****8888 发送了验证码」**。 */
  destinationHint?: string | undefined;
  /** 加载中。 */
  loading?: boolean;
  /** 验证码长度。 */
  length?: number | undefined;
}

/**
 * 二次验证表单。
 *
 * @param props the component props
 * @returns the OTP verify markup
 */
export function OtpVerifyForm({
  onVerify,
  onResend,
  onSwitchMethod,
  onBack,
  destinationHint,
  loading = false,
  length = 6,
}: OtpVerifyFormProps) {
  const t = useTranslate();
  const [code, setCode] = useState('');
  const [errorKey, setErrorKey] = useState<string | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [resendIn, setResendIn] = useState(0);

  //  ** 重发倒计时 **。
  useEffect(() => {
    if (resendIn <= 0) return;
    const timer = setTimeout(() => setResendIn(resendIn - 1), 1000);
    return () => clearTimeout(timer);
  }, [resendIn]);

  const handleVerify = useCallback(async () => {
    if (code.trim().length !== length) {
      setErrorKey('identity.error.codeRequired');
      return;
    }

    setErrorKey(undefined);
    setSubmitting(true);
    try {
      const failure = await onVerify?.(code.trim());
      if (failure) setErrorKey(failure);
    } catch {
      setErrorKey('identity.error.network');
    } finally {
      setSubmitting(false);
    }
  }, [code, length, onVerify]);

  const handleResend = useCallback(async () => {
    setErrorKey(undefined);
    try {
      const seconds = await onResend?.();
      if (seconds !== undefined) setResendIn(seconds);
    } catch {
      setErrorKey('identity.error.network');
    }
  }, [onResend]);

  const busy = loading || submitting;

  return (
    <div className="flex flex-col">
      {errorKey ? <Alert type="error" title={t(errorKey)} showIcon /> : null}

      {/**
       *  ** 目的地提示 **——
       *  ** 必须说清楚「验证码发到哪」**，
       *  ** 否则用户会去翻邮箱 **。
       */}
      {destinationHint ? (
        <Typography.Paragraph className="ss-text-tertiary !mb-4 !text-[13px]">
          {destinationHint}
        </Typography.Paragraph>
      ) : null}

      <OtpInput
        value={code}
        onChange={setCode}
        length={length}
        disabled={busy}
        ariaLabel={t('identity.field.code')}
        autoFocus
        className="mb-5"
      />

      <Button type="primary" block loading={busy} onClick={() => void handleVerify()}>
        {t('identity.action.verifyAndContinue')}
      </Button>

      {/* 「换个方式」+「重新发送」—— 一行两栏 */}
      <div className="mt-4 flex items-center justify-between">
        {onSwitchMethod ? (
          <button
            type="button"
            className="cursor-pointer border-none bg-none p-0 text-[12.5px] text-[var(--color-text-link)]"
            onClick={onSwitchMethod}
          >
            {t('identity.action.switchVerifyMethod')}
          </button>
        ) : (
          <span />
        )}

        {onResend ? (
          <button
            type="button"
            //  ** 倒计时期间禁用 ** —— ** 防止用户狂点发短信 **。
            disabled={resendIn > 0}
            className="cursor-pointer border-none bg-none p-0 text-[12.5px] text-[var(--color-text-link)] disabled:cursor-not-allowed disabled:text-[var(--color-text-quaternary)]"
            onClick={() => void handleResend()}
          >
            {resendIn > 0
              ? t('identity.action.resendCode', { seconds: resendIn })
              : t('identity.action.resendCodeNow')}
          </button>
        ) : null}
      </div>

      {onBack ? (
        <Button type="link" block onClick={onBack} className="mt-3">
          {t('identity.action.back')}
        </Button>
      ) : null}
    </div>
  );
}
