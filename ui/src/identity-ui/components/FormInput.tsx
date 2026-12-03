/**
 * 表单输入框 —— ** 接 AntD `Form.Item` 的设计系统输入框 **。
 *
 * ======================================================================
 * 为什么要有这个适配层
 * ======================================================================
 *
 * ** 两个组件的 `onChange` 契约不一样 **——
 *
 * | | 回调参数 |
 * |---|---|
 * | `packages/ui` 的 `Input` | ** 值（string）** |
 * | AntD 的 `Form.Item` 注入的 | ** 事件（ChangeEvent）** |
 *
 * ** 直接把设计系统的 `Input` 塞进 `Form.Item` **——
 * ** 表单拿不到值 **，
 * ** 提交时全是 `undefined` **。
 *
 * ** 所以这里包一层 **——
 * ** 把「事件」翻译成「值」**，
 * ** 再交给设计系统的 `Input` **。
 *
 * ======================================================================
 * 为什么不用 AntD 原始的 `Input`
 * ======================================================================
 *
 * ** 原始 `Input` 没有 `ss-input` 类 **——
 * ** 设计系统给输入框定的那些视觉规则（** 聚焦光圈、状态色 **）** 全都命不中 **。
 *
 * ** 用户的要求是「全部都改组件」**——
 * ** 认证页的输入框也该用设计系统的那套 **。
 */

'use client';

import { Input as SsInput } from '@scholarspace/ui';
import type { ReactNode } from 'react';

export interface FormInputProps {
  /** 值 —— ** AntD `Form.Item` 注入的 **。 */
  value?: string | undefined;
  /** 变更 —— ** AntD `Form.Item` 注入的（** 事件 **）**。 */
  onChange?: ((event: React.ChangeEvent<HTMLInputElement>) => void) | undefined;
  /** 占位符。 */
  placeholder?: string | undefined;
  /** 前缀图标。 */
  prefix?: ReactNode | undefined;
  /** 密码框 —— ** 自带「显示/隐藏」切换 **。 */
  password?: boolean | undefined;
  /** 浏览器自动填充语义。 */
  autoComplete?: string | undefined;
  /** 移动端键盘类型。 */
  inputMode?:
    | 'none'
    | 'text'
    | 'tel'
    | 'url'
    | 'email'
    | 'numeric'
    | 'decimal'
    | 'search'
    | undefined;
  /** 禁用。 */
  disabled?: boolean | undefined;
  /** 最大长度。 */
  maxLength?: number | undefined;
  className?: string | undefined;
}

/**
 * 接 AntD `Form.Item` 的设计系统输入框。
 *
 * @param props the component props
 * @returns the input markup
 */
export function FormInput({
  value,
  onChange,
  placeholder,
  prefix,
  password = false,
  autoComplete,
  inputMode,
  disabled = false,
  maxLength,
  className,
}: FormInputProps) {
  return (
    <SsInput
      value={value}
      //  ** 把「值」翻译成「事件」**——
      //   ** 这就是这层适配的全部意义 **。
      //
      //  ** ⚠️ 为什么不能用「假事件」**——
      //   ** AntD 的 `Form.Item` 会调 `event.persist()` **，
      //   ** 造一个残缺的事件对象 **，
      //   ** 在某些 AntD 版本里会直接抛错 **。
      //   ** 所以这里造一个「够用」的事件 **——
      //   ** `persist` 是空函数 **，** `target` 是真值 **。
      onChange={(next) => {
        onChange?.({
          target: { value: next },
          persist: () => undefined,
        } as unknown as React.ChangeEvent<HTMLInputElement>);
      }}
      {...(placeholder ? { placeholder } : {})}
      {...(prefix ? { prefix } : {})}
      password={password}
      {...(autoComplete ? { autoComplete } : {})}
      {...(inputMode ? { inputMode } : {})}
      disabled={disabled}
      {...(maxLength ? { maxLength } : {})}
      {...(className ? { className } : {})}
    />
  );
}
