/* *
 * 用户偏好 —— ** 跟 identity 那边完全一样 **。
 *
 * ⚠️ ** 为什么不直接 import `apps/web` 的 **——
 * ** ** ** ** 两个 app **不该互相 import **（** Next 的 app 之间没有依赖关系 **）。
 * ** ** * * ** ** 但**逻辑**必须是**一模一样 **——
 * ** ** * * ** ** 「每个页面的整体ui是相同的」**。
 *
 * ** ⇒ ** 复制一份**（** 也就几十行 **）。
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

/** 界面语言。*/
export type UiLocale =
  | 'zh-CN'
  | 'zh-TW'
  | 'zh-HK'
  | 'en-US'
  | 'ja-JP'
  | 'ko-KR'
  | 'fr-FR'
  | 'de-DE'
  | 'es-ES'
  | 'pt-BR'
  | 'ru-RU'
  | 'ar-EG';

/** 配色方案。*/
export type ColorSchemeId = 'aurora' | 'sky' | 'sakura' | 'amber' | 'teal' | 'slate';

/** 明暗模式。*/
export type ColorMode = 'light' | 'dark' | 'auto';

/** 密度。*/
export type Density = 'default' | 'compact';

/** 视觉预设。*/
export type VisualPreset = 'modern' | 'conservative';

/** 偏好状态。*/
export interface PreferencesState {
  /** 配色方案。*/
  scheme: ColorSchemeId;
  /** 明暗模式。*/
  colorMode: ColorMode;
  /** 密度。*/
  density: Density;
  /** 界面语言。*/
  locale: UiLocale;
  /** 视觉预设。*/
  preset: VisualPreset;
  /** 设配色方案。*/
  setScheme: (scheme: ColorSchemeId) => void;
  /** 设明暗模式。*/
  setColorMode: (mode: ColorMode) => void;
  /** 设密度。*/
  setDensity: (density: Density) => void;
  /** 设界面语言。*/
  setLocale: (locale: UiLocale) => void;
}

/**
 * 用户偏好 store。
 */
export const usePreferences = create<PreferencesState>()(
  persist(
    (set) => ({
      scheme: 'aurora',
      colorMode: 'auto',
      density: 'default',
      locale: 'zh-CN',
      preset: 'modern',
      setScheme: (scheme) => set({ scheme }),
      setColorMode: (colorMode) => set({ colorMode }),
      setDensity: (density) => set({ density }),
      setLocale: (locale) => set({ locale }),
    }),
    { name: 'scholarspace-admin-preferences' },
  ),
);
