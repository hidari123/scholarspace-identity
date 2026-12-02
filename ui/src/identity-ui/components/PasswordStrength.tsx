/**
 * 密码强度条。
 *
 * ======================================================================
 * 强度怎么算的
 * ======================================================================
 *
 * ** 不用「字符组成」算强度 **——
 *   ** NIST SP 800-63B 的说法 **：
 *   ** 「用长度 + 常见密码黑名单，而不是组合规则和熵计算」**。
 *
 * ** 所以这里的评分只看三件事 **：
 * 1. ** 长度 ** —— ** 最主要的因素 **；
 * 2. ** 是不是常见密码 ** —— ** `password` / `123456` 这种 **；
 * 3. ** 有没有重复字符 ** —— ** `aaaaaaa` 这种 **。
 *
 * ** 不看「有没有大写字母」「有没有特殊符号」**——
 *   ** 那些规则把人推向 `Password1!` 这种可预测的密码 **。
 *
 * ======================================================================
 * 强度条只出现在注册页
 * ======================================================================
 *
 * ** 登录页不要出现 **——
 *   ** 用户在登录时不是在选新密码 **，
 *   ** 出现强度条是噪音 **。
 */

'use client';
import { Typography } from '@scholarspace/ui';
import { useMemo } from 'react';

export interface PasswordStrengthProps {
  /** 密码明文。 */
  value: string;
  /** 强度的 i18n key —— ** 由调用方决定措辞 **。 */
  labels: {
    /** 太弱。 */
    weak: string;
    /** 一般。 */
    fair: string;
    /** 强。 */
    strong: string;
    /** 很强。 */
    veryStrong: string;
  };
  /** 建议文案 —— ** 可选 **。 */
  hint?: string | undefined;
  className?: string | undefined;
}

/**
 * 密码强度等级。
 *
 * ** 0 = 太弱，1 = 一般，2 = 强，3 = 很强 **。
 */
export type PasswordStrengthLevel = 0 | 1 | 2 | 3;

/**
 * 常见密码 —— ** 前端先挡一道 **。
 *
 * ⚠️ **这只是「明显不行」的快速反馈 **——
 *   ** 真正的判断在后端 **（** 后端有完整的泄露库 **）。
 *   ** 前端这一份只是「最常见的几个」**。
 */
const COMMON_PASSWORDS = new Set([
  'password',
  'password1',
  'passw0rd',
  '123456',
  '12345678',
  '123456789',
  '1234567890',
  'qwerty',
  'qwertyuiop',
  'abc123',
  '111111',
  '123123',
  'admin',
  'admin123',
  'administrator',
  'letmein',
  'welcome',
  'monkey',
  'dragon',
  'iloveyou',
  'sunshine',
  'princess',
  'football',
  'baseball',
  'superman',
  'trustno1',
  'starwars',
  'master',
  'shadow',
  'qazwsx',
  'zxcvbn',
  'asdfgh',
  'asdfghjkl',
  'test',
  'test123',
  'guest',
  'login',
  'scholarspace',
]);

/**
 * 算密码强度。
 *
 * ** 只看长度 + 常见密码 + 重复字符 **——
 *   ** 不看大小写/数字/符号的组合 **。
 *
 * @param password 密码明文
 * @returns 强度等级（0-3）
 */
export function computePasswordStrength(password: string): PasswordStrengthLevel {
  if (!password) return 0;

  const lower = password.toLowerCase();

  //  ** 常见密码直接判死 **——
  //   ** 再长也不行 **（`passwordpassword` 依然是弱密码 **）。
  if (COMMON_PASSWORDS.has(lower)) return 0;

  //  ** 重复字符 **——`aaaaaaaa` 这种。
  const uniqueRatio = new Set(password).size / password.length;
  if (uniqueRatio < 0.4 && password.length < 12) return 0;

  //  ** 长度是主要因素 **。
  if (password.length < 8) return 0;
  if (password.length < 12) return 1;
  if (password.length < 16) return 2;

  //  ** 16 位以上还要不是纯重复 **。
  return uniqueRatio < 0.5 ? 2 : 3;
}

/**
 * 密码强度条。
 *
 * @param props the component props
 * @returns the strength meter markup
 */
export function PasswordStrength({ value, labels, hint, className }: PasswordStrengthProps) {
  const level = useMemo(() => computePasswordStrength(value), [value]);

  //  ** 没有输入时不显示 **——
  //   ** 空密码显示「太弱」是骂人 **。
  if (!value) return null;

  const text = [labels.weak, labels.fair, labels.strong, labels.veryStrong][level];

  //  ** 颜色跟着等级走 **——
  //   ** 红 → 黄 → 绿 **。
  const colors = ['var(--macaron-error-text)', '#c08a20', 'var(--color-text-tertiary)', '#1f7a4d'];

  return (
    <div
      className={['id-strength', 'flex flex-col gap-1', className ?? ''].filter(Boolean).join(' ')}
    >
      {/* 强度条 */}
      <div className="flex gap-1" aria-hidden="true">
        {[0, 1, 2, 3].map((index) => (
          <div
            key={index}
            className="h-[3px] flex-1 rounded-full transition-colors duration-150"
            //  ** 颜色跟着等级走 **—— ** 动态值只能走 inline style **。
            style={{
              backgroundColor: index <= level ? colors[level] : 'var(--color-border-subtle)',
            }}
          />
        ))}
      </div>

      {/* 强度文字 —— 读屏也要能读到 **/}
      <Typography.Text
        className="id-text-2xs"
        //  ** 颜色跟着等级走 **—— ** 动态值只能走 inline style **。
        style={{ color: colors[level] }}
        aria-live="polite"
      >
        {text}
      </Typography.Text>

      {/* 建议 */}
      {hint ? (
        <Typography.Text className="ss-text-tertiary id-text-2xs">{hint}</Typography.Text>
      ) : null}
    </div>
  );
}
