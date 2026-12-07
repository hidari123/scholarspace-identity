'use client';

/**
 * 授权同意页 —— ** 「要不要让这个站知道我是谁」**。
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
 */

import { ConsentForm } from '@scholarspace/identity-ui';
import { AuthFooter, AuthPage, SiteBrand, SiteUserTrigger } from '@scholarspace/ui';
import { useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';

import { fetchConsentInfo, submitConsent } from '../../api/consent';

/**
 * 授权同意页。
 *
 * @returns 渲染结果
 */
export function ConsentScreen() {
  const params = useSearchParams();
  const requestId = params.get('request_id') ?? '';

  const [clientName, setClientName] = useState('');
  const [clientDescription, setClientDescription] = useState('');
  const [scopes, setScopes] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (!requestId) {
      setLoading(false);
      setError('identity.error.invalidState');
      return;
    }

    let cancelled = false;
    void (async () => {
      try {
        const info = await fetchConsentInfo(requestId);
        if (cancelled) return;
        setClientName(info.client_name || info.client_id);
        setClientDescription(info.client_description);
        setScopes(info.scopes);
      } catch {
        if (!cancelled) {
          setError('identity.error.consentFailed');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [requestId]);

  const handleDecision = useCallback(
    async (granted: boolean) => {
      try {
        const result = await submitConsent(requestId, granted);
        //  ** ⚠️ 同意或拒绝都跳回去 **——
        //   ** ** 站侧在等一个结果 **。
        window.location.href = result.authorization_url;
        return undefined;
      } catch {
        return 'identity.error.consentFailed';
      }
    },
    [requestId],
  );

  return (
    <AuthPage
      brand={<SiteBrand />}
      footer={<AuthFooter privacyHref="/privacy" termsHref="/terms" />}
      topRight={<SiteUserTrigger label="登录" />}
    >
      <ConsentForm
        clientDescription={clientDescription}
        clientName={clientName}
        loading={loading}
        onDecision={handleDecision}
        scopes={scopes}
      />
      {error ? <p className="text-sm text-[var(--color-text-secondary)]">{error}</p> : null}
    </AuthPage>
  );
}
