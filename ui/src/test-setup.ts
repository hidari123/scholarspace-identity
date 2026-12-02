/* *
 * 测试环境准备—— jsdom 缺的浏览器 API。
 *
 * **为什么需要**——
 *   jsdom**没有实现**`window.matchMedia`，
 *   但 AntD 的响应式组件（`Grid` / `Row` / `Col` / `Sider`）
 *   和 `packages/ui` 的 `useBreakpoint` 都依赖它。
 * **不 polyfill 的话**，一渲染这些组件就报
 *   `window.matchMedia is not a function`。
 */

/* *
 * matchMedia 的最小实现。
 *
 * **只实现我们要的**——
 *   `matches` 固定为 `false`（视口当作最窄），
 *   `addListener` / `removeListener` 是空函数（jsdom 里不会真的触发）。
 *
 * @param query 媒体查询字符串
 * @returns MediaQueryList 模拟对象
 */
function createMediaQueryList(query: string): MediaQueryList {
  return {
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {
      // **空实现**—— jsdom 不会真的派发变化
    },
    removeListener: () => {
      // **空实现**
    },
    addEventListener: () => {
      // **空实现**
    },
    removeEventListener: () => {
      // **空实现**
    },
    dispatchEvent: () => false,
  } as unknown as MediaQueryList;
}

if (typeof window !== 'undefined' && !window.matchMedia) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: createMediaQueryList,
  });
}

/* *
 * **IntersectionObserver**—— jsdom 也没有。
 *   动效原语（`useInView` 之类）和懒加载图片会用到。
 */
if (typeof window !== 'undefined' && !window.IntersectionObserver) {
  class MockIntersectionObserver implements IntersectionObserver {
    readonly root = null;
    readonly rootMargin = '';
    readonly thresholds: ReadonlyArray<number> = [];

    observe(): void {
      // **空实现**
    }
    unobserve(): void {
      // **空实现**
    }
    disconnect(): void {
      // **空实现**
    }
    takeRecords(): IntersectionObserverEntry[] {
      return [];
    }
  }

  Object.defineProperty(window, 'IntersectionObserver', {
    writable: true,
    value: MockIntersectionObserver,
  });
}

/* *
 * **ResizeObserver**—— jsdom 也没有。
 *   AntD 的 `Drawer` / `Splitter` 会用到。
 */
if (typeof window !== 'undefined' && !window.ResizeObserver) {
  class MockResizeObserver implements ResizeObserver {
    observe(): void {
      // **空实现**
    }
    unobserve(): void {
      // **空实现**
    }
    disconnect(): void {
      // **空实现**
    }
  }

  Object.defineProperty(window, 'ResizeObserver', {
    writable: true,
    value: MockResizeObserver,
  });
}
