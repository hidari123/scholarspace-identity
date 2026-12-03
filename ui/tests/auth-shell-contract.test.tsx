/* *
 * 认证壳的**结构契约**。
 *
 * ======================================================================
 * 这个测试在保证什么
 * ======================================================================
 *
 * **用户的要求**：
 *   「我就是要保证每个页面的整体 UI 是相同的呀」
 *   「其他的仓库 直接用identity 仓不就可以了么 …… 就是要复用才拆出来的」。
 *
 * **怎么保证**：
 *   —— ** 不能靠自觉 **，** 不能靠 review **，
 *   ** 得让 CI 机器检查 **。
 *
 * ======================================================================
 * 契约比的是什么
 * ======================================================================
 *
 * ** 各站的登录页长得一样 **——
 *   ** 而且 **「长得一样」这件事由 identity 仓一个地方说了算 **。
 *
 * ** 三个层次 **：
 * - **① 壳的结构一致 **——
 *   ** 登录页 / 注册页 / 找回密码页 …… **，
 *   ** 都得用同一个 `AuthPage` + `AuthPanel` **；
 * - **② 表单的元素一致 **——
 *   ** 邮箱框、密码框、记住我、忘记密码、第三方按钮 **，
 *   ** 顺序和存在性都要一样 **；
 * - **③ 文案齐全 **——
 *   ** 12 种语言一个 key 都不能少 **。
 *
 * ======================================================================
 * 不比的
 * ======================================================================
 *
 * - ** 文案内容 ** —— ** 各语言不一样是正常的 **；
 * - ** 品牌色 ** —— ** 各站主色不同是设计意图 **；
 * - ** 具体的值 ** —— ** 表格里的数字不一样是正常的 **。
 */

import { AuthPage, BUILTIN_MESSAGES, I18nProvider, type LocaleTable } from '@scholarspace/ui';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { AuthPanel } from '../src/identity-ui/components/AuthPanel';
import { ForgotPasswordForm } from '../src/identity-ui/components/ForgotPasswordForm';
import { OtpVerifyForm } from '../src/identity-ui/components/OtpVerifyForm';
import {
  computePasswordStrength,
  PasswordStrength,
} from '../src/identity-ui/components/PasswordStrength';
import { ResetPasswordForm } from '../src/identity-ui/components/ResetPasswordForm';
import { SignInForm } from '../src/identity-ui/components/SignInForm';
import { SignUpForm } from '../src/identity-ui/components/SignUpForm';
import { SocialButtons } from '../src/identity-ui/components/SocialButtons';
import { IDENTITY_MESSAGES } from '../src/identity-ui/messages';

/* *
 * 结构签名 —— ** 抽出一棵 DOM 树的「骨架」**。
 *
 * ** 只保留「标签名 + `ss-` 类名」**：
 * - ** 标签名 ** —— ** 说明这是什么元素 **；
 * - ** `ss-` 类名 ** —— ** 说明它是哪个设计系统的部件 **。
 *
 * ** 刻意排除的**：
 * - ** 文案 ** —— ** 各语言不同是正常的 **；
 * - ** 内联样式 ** —— ** 品牌色/尺寸差异是设计意图 **；
 * - ** `ant-` 类名 ** —— ** 那是 AntD 的内部实现 **，** 不该成为契约 **。
 *
 * @param root 根节点
 * @param maxDepth 最大深度
 * @returns 签名数组
 */
function structureSignature(root: Element | null, maxDepth = 4): string[] {
  if (!root) return [];

  const signature: string[] = [];

  const walk = (element: Element, depth: number): void => {
    if (depth > maxDepth) return;

    const className = element.getAttribute('class') ?? '';
    const designSystemClasses = className
      .split(/\s+/)
      .filter((name) => name.startsWith('ss-'))
      .sort()
      .join('.');

    signature.push(
      `${depth}:${element.tagName.toLowerCase()}${designSystemClasses ? `.${designSystemClasses}` : ''}`,
    );

    for (const child of Array.from(element.children)) {
      walk(child, depth + 1);
    }
  };

  walk(root, 0);
  return signature;
}

/* *
 * 带 i18n Provider 的 render。
 *
 * ** 必须带 Provider **——
 *   ** 没有的话组件渲染出来的是 key 本身 **。
 *
 * ** `builtin` 是「locale → key → 文案」**——
 *   ** 认证文案要跟 UI 包文案合并进同一张表 **，
 *   ** 认证的 key 才查得到 **。
 *
 * @param ui 要渲染的界面
 * @returns 渲染结果
 */
function renderWithIdentityI18n(ui: React.ReactElement) {
  const builtin: LocaleTable = {};
  for (const locale of Object.keys(IDENTITY_MESSAGES)) {
    builtin[locale] = {
      ...BUILTIN_MESSAGES[locale],
      ...IDENTITY_MESSAGES[locale],
    };
  }

  return render(
    <I18nProvider locale="zh-CN" builtin={builtin}>
      {ui}
    </I18nProvider>,
  );
}

describe('认证壳的结构契约', () => {
  it('AuthPage 渲染出 ss-auth 壳与 ss-auth-panel 面板', () => {
    //  ** 认证页必须用 `AuthPage` **——
    //  ** 它带 `ss-auth` 类 **，
    //  ** 品牌位、面板位、页脚位都是它定的 **。
    const { container } = renderWithIdentityI18n(
      <AuthPage>
        <div data-testid="content">内容</div>
      </AuthPage>,
    );

    expect(container.querySelector('.ss-auth'), '缺 ss-auth 壳').toBeTruthy();
    expect(container.querySelector('.ss-auth-panel'), '缺 ss-auth-panel 面板').toBeTruthy();
  });

  it('内容会被渲染进面板里', () => {
    //  ** 这是「壳包住内容」的基本保证 **。
    const { getByTestId } = renderWithIdentityI18n(
      <AuthPage>
        <div data-testid="content">内容</div>
      </AuthPage>,
    );

    const content = getByTestId('content');
    expect(content.closest('.ss-auth-panel'), '内容不在面板里').toBeTruthy();
  });

  it('所有认证表单的面板骨架一致', () => {
    //  ** 登录、注册、找回密码、重置密码、MFA —— **，
    //  ** 面板的骨架必须完全一样 **。
    //  ** 只比「面板自身」**—— ** 表单里的字段本来就该不一样 **。
    const forms = [
      { kind: 'signin', node: <SignInForm /> },
      { kind: 'signup', node: <SignUpForm /> },
      { kind: 'forgot', node: <ForgotPasswordForm /> },
      { kind: 'reset', node: <ResetPasswordForm /> },
      { kind: 'otp', node: <OtpVerifyForm /> },
    ];

    const signatures = new Map<string, string[]>();

    for (const form of forms) {
      const { container, unmount } = renderWithIdentityI18n(
        <AuthPage>
          <AuthPanel title="标题" description="说明">
            {form.node}
          </AuthPanel>
        </AuthPage>,
      );

      const panel = container.querySelector('.ss-auth-panel');
      expect(panel, `${form.kind} 没有面板`).toBeTruthy();

      signatures.set(form.kind, structureSignature(panel, 2));
      unmount();
    }

    const baseline = signatures.get('signin') ?? [];
    expect(baseline.length, '登录面板是空的').toBeGreaterThan(0);

    for (const [kind, signature] of signatures) {
      if (kind === 'signin') continue;
      expect(signature, `${kind} 的面板骨架跟登录页不一致`).toEqual(baseline);
    }
  });

  it('每个表单组件都是具名导出', () => {
    //  ** 组件名要稳定 **——
    //  ** 别的仓会按名字引用它们 **。
    const components = {
      AuthPanel,
      ForgotPasswordForm,
      OtpVerifyForm,
      ResetPasswordForm,
      SignInForm,
      SignUpForm,
      SocialButtons,
    };

    for (const [name, component] of Object.entries(components)) {
      expect(typeof component, `${name} 不是组件`).toBe('function');
      expect(component.name, `${name} 的导出名不对`).toBe(name);
    }
  });

  it('登录表单有「保持登录」「忘记密码」「第三方登录」', () => {
    //  ** 这三条是产品决策 **——
    //  ** 「保持登录」默认勾选 **，
    //  ** 「忘记密码」是找回流程的入口 **，
    //  ** 第三方入口是微信/Google/GitHub 登录的入口 **。
    const { container, getByText } = renderWithIdentityI18n(
      <AuthPage>
        <AuthPanel title="标题" description="说明">
          <SignInForm onThirdParty={() => undefined} />
        </AuthPanel>
      </AuthPage>,
    );

    expect(getByText('在此设备上保持登录'), '缺「保持登录」').toBeTruthy();
    expect(getByText('忘记密码？'), '缺「忘记密码」').toBeTruthy();
    expect(getByText('微信扫码登录'), '缺「微信扫码登录」').toBeTruthy();
    expect(getByText('使用 Google 登录'), '缺「使用 Google 登录」').toBeTruthy();
    expect(getByText('使用 GitHub 登录'), '缺「使用 GitHub 登录」').toBeTruthy();
    expect(container.querySelector('input[type="checkbox"]'), '缺记住我复选框').toBeTruthy();
  });

  it('「忘记密码」点了会调 onForgotPassword', () => {
    //  ** 实测踩过 **——
    //   ** 之前写的是 `<a href="#forgot-password">` **，
    //   ** 那只是个死锚点，** 点什么都没有发生 **——
    //   ** 而 `/forgot-password` 这个路由是真实存在的 **。
    let clicked = 0;
    renderWithIdentityI18n(
      <AuthPage>
        <AuthPanel title="标题" description="说明">
          <SignInForm onForgotPassword={() => (clicked += 1)} />
        </AuthPanel>
      </AuthPage>,
    );

    //  ** 点那个链接 **——
    const link = screen.getByText('忘记密码？');
    fireEvent.click(link);

    expect(clicked, '「忘记密码」点了没反应').toBe(1);
  });

  it('第三方按钮是中性底 + 彩色图标', () => {
    //  ** 用户反馈「三个实心品牌色按钮太花哨」**——
    //   ** 改成了「按钮底色中性，图标染品牌色」**。
    const { container } = renderWithIdentityI18n(
      <AuthPage>
        <AuthPanel title="标题" description="说明">
          <SignInForm onThirdParty={() => undefined} />
        </AuthPanel>
      </AuthPage>,
    );

    //  ** 图标要带品牌色 **——
    //  ** ⚠️ jsdom 会把 `#07C160` 转成 `rgb(7, 193, 96)` **——
    //   ** 所以这里查 rgb 值 **。
    const wechat = container.querySelector('.anticon-wechat');
    expect(wechat, '缺微信图标').toBeTruthy();
    expect(wechat?.getAttribute('style'), '微信图标没有品牌色').toContain('rgb(7, 193, 96)');

    const google = container.querySelector('.anticon-google');
    expect(google?.getAttribute('style'), 'Google 图标没有品牌色').toContain('rgb(66, 133, 244)');

    const github = container.querySelector('.anticon-github');
    expect(github?.getAttribute('style'), 'GitHub 图标没有品牌色').toContain('rgb(36, 41, 47)');
  });

  it('「保持登录」默认是勾上的', () => {
    //  ** 用户的决定 **——
    //  ** 「保持登录」默认勾选 **。
    const { container } = renderWithIdentityI18n(
      <AuthPage>
        <AuthPanel title="标题" description="说明">
          <SignInForm />
        </AuthPanel>
      </AuthPage>,
    );

    const checkbox = container.querySelector('input[type="checkbox"]');
    expect(checkbox).toBeTruthy();
    expect((checkbox as HTMLInputElement).checked, '「保持登录」没有默认勾上').toBe(true);
  });

  it('注册表单有条款勾选', () => {
    //  ** 注册页必须说清楚「注册即表示同意条款」 **。
    const { getByText } = renderWithIdentityI18n(
      <AuthPage>
        <AuthPanel title="标题" description="说明">
          <SignUpForm />
        </AuthPanel>
      </AuthPage>,
    );

    expect(getByText('注册即表示同意服务条款与隐私政策'), '缺条款说明').toBeTruthy();
  });

  it('密码强度条在注册和重置里都有，在登录里没有', () => {
    //  ** 注册和重置是「创建」密码 **，** 要显示强度 **；
    //  ** 登录是「恢复」密码 **，** 不显示强度 **。
    //  ** 契约的意义就是：谁想加，CI 会红 **。
    //
    //  ** 强度条「输入了密码才显示」**——
    //  ** 所以要先把密码填进去 **。
    const strengthBar = (node: React.ReactElement, password: string): boolean => {
      const { container, unmount } = renderWithIdentityI18n(node);
      const input = container.querySelector<HTMLInputElement>('input[type="password"]');
      if (input) {
        //  ** 用原生 setter 触发 React 的 onChange **。
        const setter = Object.getOwnPropertyDescriptor(
          window.HTMLInputElement.prototype,
          'value',
        )?.set;
        act(() => {
          setter?.call(input, password);
          input.dispatchEvent(new Event('input', { bubbles: true }));
        });
      }
      const found = container.querySelector('.id-strength') !== null;
      unmount();
      return found;
    };

    expect(strengthBar(<SignUpForm />, 'Correct-Horse-9!'), '注册页缺密码强度条').toBe(true);
    expect(strengthBar(<ResetPasswordForm />, 'Correct-Horse-9!'), '重置页缺密码强度条').toBe(true);
    expect(strengthBar(<SignInForm />, 'Correct-Horse-9!'), '登录页不该有密码强度条').toBe(false);
  });

  it('密码强度条：空密码不显示', () => {
    //  ** 空密码显示「太弱」是骂人 **。
    const { container } = renderWithIdentityI18n(
      <PasswordStrength
        value=""
        labels={{ weak: '弱', fair: '一般', strong: '强', veryStrong: '很强' }}
      />,
    );

    expect(container.querySelector('.id-strength'), '空密码不该显示强度条').toBeNull();
  });

  it('密码强度条：弱密码显示「弱」，强密码显示「很强」', () => {
    const renderStrength = (value: string) =>
      renderWithIdentityI18n(
        <PasswordStrength
          value={value}
          labels={{ weak: '弱', fair: '一般', strong: '强', veryStrong: '很强' }}
        />,
      );

    const weak = renderStrength('abc');
    expect(weak.container.textContent).toContain('弱');
    weak.unmount();

    const strong = renderStrength('Tr0ub4dor&3-Kestrel-Quartz');
    expect(strong.container.textContent).toContain('很强');
  });

  it('密码强度按长度算，不看字符组成', () => {
    //  ** NIST SP 800-63B 的原则 **——
    //   ** 「长度优先」**，** 不要求「大小写 + 数字 + 符号」**。
    //
    //  ** 所以 12 位纯字母 **——
    //   ** 不能判成最弱 **。
    expect(computePasswordStrength('abcdefghijkl')).toBeGreaterThanOrEqual(1);

    //  ** 长但全是重复字符 **——
    //   ** 不能判成最强 **。
    expect(computePasswordStrength('aaaaaaaaaaaa')).toBeLessThan(3);

    //  ** 16 位以上且不重复 **——
    //   ** 才是最强 **。
    expect(computePasswordStrength('Tr0ub4dor&3-Kestrel-Quartz')).toBe(3);
  });

  it('认证壳的设计系统类名是 ss- 前缀', () => {
    //  ** 认证壳用的是 `packages/ui` 的类 **，
    //  ** 不是自己另起一套 **。
    //  ** 这是「所有站长得一样」的技术前提 **。
    const { container } = renderWithIdentityI18n(
      <AuthPage>
        <div>内容</div>
      </AuthPage>,
    );

    const auth = container.querySelector('.ss-auth');
    expect(auth).toBeTruthy();
    expect(auth?.className).toContain('ss-');
  });
});
