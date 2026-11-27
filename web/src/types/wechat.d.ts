/**
 * 微信 JS-SDK 的全局类型。
 *
 * 为什么需要这个文件
 *   微信没有 npm 包，SDK 是运行时注入的 `<script>`，
 *   TypeScript 不知道 `window.wx` 存在。
 */

declare global {
  interface Window {
    /**
     * 微信 JS-SDK 的全局对象。
     *
     * 只在 SDK 加载后才有值 ——
     *   用之前必须先 `await loadWeChatSdk()`。
     */
    wx?: {
      /** 配置 JS-SDK。 */
      config: (options: Record<string, unknown>) => void;
      /** 分享设置。 */
      ready?: (callback: () => void) => void;
      /** 错误回调。 */
      error?: (callback: (result: unknown) => void) => void;
      [key: string]: unknown;
    };
  }
}

export {};
