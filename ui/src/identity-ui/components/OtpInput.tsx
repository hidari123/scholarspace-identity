/**
 * OTP 验证码输入 —— 6 格分格输入。
 *
 * ======================================================================
 * 为什么自己写（而不是直接用 AntD 的 Input）
 * ======================================================================
 *
 * ** AntD 没有「分格输入」这个组件 **——
 *   ** `Input` 是一次性输入 **，
 *   ** 但验证码场景要「一格一格」**，
 *   ** 用户看到的是 6 个独立的框 **。
 *
 * ** 这里用的是 AntD 的 `Input`（`AntdInput`）**——
 *   ** 不是自己画 `<input>` **。
 *   ** 为什么用原版而不是我们的 `Input` 包装 **：
 *   - ** 需要 `ref`** —— ** 要 `focus()` 到指定格子 **；
 *   - ** 需要 `onKeyDown` / `onPaste`** —— ** 要处理退格/粘贴 **；
 *   - ** 需要 `inputMode`** —— ** 手机上要弹数字键盘 **。
 *
 * ** 我们的 `Input` 包装刻意没暴露这些 **——
 *   ** 它面向「普通文本输入」**，** 不该为验证码场景开特例 **。
 *
 * ======================================================================
 * 关键交互
 * ======================================================================
 *
 * - ** 粘贴一次填满 ** —— 6 位验证码是「复制粘贴」来的，不是手打的
 * - ** 退格回到上一格 ** —— 删完当前格要能往前删
 * - ** 自动跳下一格 ** —— 输完自动跳
 * - ** 方向键可以在格子间移动 **
 * - ** `inputmode="numeric"` ** —— 手机上弹数字键盘
 * - ** `autocomplete="one-time-code"` ** —— iOS Safari 自动填充短信验证码
 */

'use client';
import { AntdInput as Input } from '@scholarspace/ui';
import { useCallback, useRef } from 'react';

export interface OtpInputProps {
  /** 当前值 —— ** 始终是定长字符串 **（** 不足的位用空串补 **）。 */
  value: string;
  /** 变化回调 —— ** 参数是完整的定长字符串 **。 */
  onChange: (value: string) => void;
  /** 格数 —— ** 默认 6 **。 */
  length?: number | undefined;
  /** 失效（过期 / 提交中）。 */
  disabled?: boolean | undefined;
  /** 无障碍标签 —— ** 必填 **，** 屏幕阅读器要读到 **。 */
  ariaLabel: string;
  /** 自动聚焦。 */
  autoFocus?: boolean | undefined;
  className?: string | undefined;
}

/**
 * OTP 验证码输入。
 *
 * @param props the component props
 * @returns the OTP input markup
 */
export function OtpInput({
  value,
  onChange,
  length = 6,
  disabled = false,
  ariaLabel,
  autoFocus = false,
  className,
}: OtpInputProps) {
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  /**
   *  ** 把值补齐到定长 **——
   *   ** 少补空格，多截断 **，
   *   ** 保证每一格都能按下标取到 **。
   *
   *  ** `id` 是稳定的 **——
   *   ** 格子位置永远不变 **，** 不会因为输入而重排 **。
   */
  const cells = Array.from({ length }, (_, index) => ({
    id: `otp-cell-${index}`,
    value: value[index] ?? '',
  }));

  const focusAt = useCallback((index: number) => {
    const input = refs.current[index];
    if (input) {
      input.focus();
      input.select();
    }
  }, []);

  /** 处理第 index 格的输入。 */
  const handleChange = useCallback(
    (index: number, next: string) => {
      //  ** 只留数字 **—— 验证码就是数字。
      const digits = next.replace(/\D/g, '').slice(0, length);
      if (!digits) {
        //  ** 删空了 **—— 保留前面的，清掉这一位。
        const cleared = [...value];
        cleared[index] = '';
        onChange(cleared.join('').slice(0, length));
        return;
      }

      //  ** 把数字铺到当前格及之后 **——
      //   ** 支持「粘贴到中间」**。
      const next2 = [...value];
      let cursor = index;
      for (const digit of digits) {
        if (cursor >= length) break;
        next2[cursor] = digit;
        cursor += 1;
      }
      onChange(next2.join('').slice(0, length));

      //  ** 自动跳到下一个空格 **。
      if (cursor < length) focusAt(cursor);
    },
    [focusAt, length, onChange, value],
  );

  /** 处理键盘。 */
  const handleKeyDown = useCallback(
    (index: number, event: React.KeyboardEvent<HTMLInputElement>) => {
      if (event.key === 'Backspace') {
        //  ** 当前格有值就删当前格 **，
        //   ** 当前格空着就退到上一格 **。
        if (cells[index]?.value) {
          const next = [...value];
          next[index] = '';
          onChange(next.join('').slice(0, length));
          return;
        }
        if (index > 0) {
          event.preventDefault();
          const next = [...value];
          next[index - 1] = '';
          onChange(next.join('').slice(0, length));
          focusAt(index - 1);
        }
        return;
      }

      if (event.key === 'ArrowLeft' && index > 0) {
        event.preventDefault();
        focusAt(index - 1);
        return;
      }

      if (event.key === 'ArrowRight' && index < length - 1) {
        event.preventDefault();
        focusAt(index + 1);
      }
    },
    [cells, focusAt, length, onChange, value],
  );

  /** 处理粘贴 —— ** 一次填满 **。 */
  const handlePaste = useCallback(
    (event: React.ClipboardEvent<HTMLInputElement>) => {
      event.preventDefault();
      const pasted = event.clipboardData.getData('text').replace(/\D/g, '').slice(0, length);
      if (!pasted) return;
      onChange(pasted.padEnd(length, ' ').slice(0, length));
      focusAt(Math.min(pasted.length, length - 1));
    },
    [focusAt, length, onChange],
  );

  return (
    /**
     *  ** 用 `<fieldset>` 而不是 `role="group"` **——
     *   ** 语义等价 **（** `fieldset` 的隐含 role 就是 group **），
     *   ** 但 `<fieldset>` 是 HTML 原生元素 **，
     *   ** 读屏软件对它支持更好 **。
     */
    <fieldset
      className={['flex justify-center gap-2 border-none p-0', className ?? '']
        .filter(Boolean)
        .join(' ')}
      aria-label={ariaLabel}
    >
      {/**
       *  ** 用 `cell.id` 当 key **——
       *   ** 不用数组下标 **——
       *   ** 下标当 key 是 lint 错误 **，
       *   ** 而且 `cells` 每次渲染都是新数组 **。
       */}
      {cells.map((cell, index) => (
        <Input
          key={cell.id}
          ref={(element) => {
            refs.current[index] = element as HTMLInputElement | null;
          }}
          //  ** value 传空串而不是 undefined **——
          //   ** 受控组件必须给确定的 value **。
          value={cell.value}
          onChange={(event) => handleChange(index, event.target.value)}
          onKeyDown={(event) => handleKeyDown(index, event)}
          onPaste={handlePaste}
          disabled={disabled}
          autoFocus={autoFocus && index === 0}
          //  ** 每一格单独标位置 **——
          //   ** 整个组用 aria-label 标 **，
          //   ** 读屏能知道「第几格」**。
          aria-label={`${ariaLabel} ${index + 1}/${length}`}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={length}
          //  ** 视觉上居中 **。
          className="!w-[42px] !px-0 !text-center !text-lg !font-semibold"
        />
      ))}
    </fieldset>
  );
}
