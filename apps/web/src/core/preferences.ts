/* *
 * 用户偏好—— 界面语言 + 配色方案 + 品牌色。
 *
 * **偏好要持久化**——
 * 用户切了语言，刷新页面不该弹回默认。
 *
 * **只存「用户选了啥」，不存「算出来的结果」**——
 * 比如不存 AntD 的 locale 对象，只存 `'zh-CN'`。
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

/** 界面语言。*/
export type UiLocale =
  | 'zh-CN'
  | 'en-US'
  | 'ja-JP'
  | 'ko-KR'
  | 'fr-FR'
  | 'de-DE'
  | 'es-ES'
  | 'ar-EG';

/* *
 * 配色方案 ID。
 *
 * **对应 `packages/ui` 的 `COLOR_SCHEMES`**——
 *    整套配色（主色 + 语义色 + 背景层次 + 文本层次）。
 */
export type ColorSchemeId = 'aurora' | 'sky' | 'sakura' | 'amber' | 'teal' | 'slate';

/** 颜色模式。*/
export type ColorMode = 'light' | 'dark' | 'auto';

/** 界面密度。*/
export type Density = 'default' | 'compact';

/* *
 * 视觉档位。
 *
 * **对应 `packages/ui` 的 `VisualPreset`**——
 *   `modern` 圆润现代 / `conservative` 方正克制。
 */
export type VisualPreset = 'modern' | 'conservative';

/** 偏好状态。*/
export interface PreferencesState {
  /** 界面语言。*/
  locale: UiLocale;
  /** 配色方案。*/
  scheme: ColorSchemeId;
  /** 品牌主色（十六进制）—— 覆盖方案的主色。*/
  brandColor: string | null;
  /** 颜色模式。*/
  colorMode: ColorMode;
  /** 界面密度。*/
  density: Density;
  /** 视觉档位。*/
  visualPreset: VisualPreset;

  /** 切语言。*/
  setLocale: (locale: UiLocale) => void;
  /** 切配色方案。*/
  setScheme: (scheme: ColorSchemeId) => void;
  /** 改品牌色。*/
  setBrandColor: (brandColor: string | null) => void;
  /** 改颜色模式。*/
  setColorMode: (mode: ColorMode) => void;
  /** 改密度。*/
  setDensity: (density: Density) => void;
  /** 改视觉档位。*/
  setVisualPreset: (preset: VisualPreset) => void;
}

/* *
 * 偏好 store。
 *
 * **localStorage 存不下就当没存**——
 * 隐私模式下 `localStorage` 会抛异常，
 * 不能让整个应用崩掉。
 */
export const usePreferences = create<PreferencesState>()(
  persist(
    (set) => ({
      locale: 'zh-CN',
      // **默认「极光」**—— 蓝紫渐变感，记忆点最强
      scheme: 'aurora',
      brandColor: null,
      colorMode: 'auto',
      density: 'default',
      // **默认「现代」**—— 圆润、轻阴影、半粗字重
      visualPreset: 'modern',

      setLocale: (locale) => set({ locale }),
      setScheme: (scheme) => set({ scheme }),
      setBrandColor: (brandColor) => set({ brandColor }),
      setColorMode: (colorMode) => set({ colorMode }),
      setDensity: (density) => set({ density }),
      setVisualPreset: (visualPreset) => set({ visualPreset }),
    }),
    {
      name: 'scholarspace-preferences',
      // **存哪些字段**—— 函数不要存
      partialize: (state) => ({
        locale: state.locale,
        scheme: state.scheme,
        brandColor: state.brandColor,
        colorMode: state.colorMode,
        density: state.density,
        visualPreset: state.visualPreset,
      }),
    },
  ),
);
