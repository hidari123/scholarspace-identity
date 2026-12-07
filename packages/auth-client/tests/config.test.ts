/**
 * 配置收口的测试 —— **「改一个地址就能切部署形态」**。
 *
 * **这些测试锁的是「契约」**——
 *    · ** 变量名有多个别名 **（** 老配置不用改 **）；
 *    · ** 末尾斜杠统一去掉 **；
 *    · ** 形态决定注册模式的默认值 **；
 *    · ** 认不出来的值**退回安全默认 **。
 */

import { describe, expect, it } from 'vitest';

import {
  browserBaseUrl,
  type ConfigSource,
  DEPLOYMENT_MODES,
  REGISTRATION_MODES,
  resolveConfig,
  trimUrl,
} from '../src/auth-client/config';

describe('trimUrl', () => {
  it('去掉末尾斜杠', () => {
    expect(trimUrl('http://127.0.0.1:8002/')).toBe('http://127.0.0.1:8002');
    expect(trimUrl('http://127.0.0.1:8002///')).toBe('http://127.0.0.1:8002');
  });

  it('没有末尾斜杠就不动', () => {
    expect(trimUrl('http://127.0.0.1:8002')).toBe('http://127.0.0.1:8002');
  });

  it('空串不动', () => {
    expect(trimUrl('')).toBe('');
  });
});

describe('resolveConfig', () => {
  it('没配就用本地默认值', () => {
    const config = resolveConfig({});

    expect(config.identityUrl).toBe('http://127.0.0.1:8002');
    expect(config.authUrl).toBe('http://127.0.0.1:8001');
    expect(config.mode).toBe('development');
  });

  it('NEXT_PUBLIC_API_BASE_URL 优先', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: 'http://a.test',
      IDENTITY_URL: 'http://b.test',
    });

    expect(config.identityUrl).toBe('http://a.test');
  });

  it('IDENTITY_URL 是老名字，也认', () => {
    const config = resolveConfig({ IDENTITY_URL: 'http://b.test' });

    expect(config.identityUrl).toBe('http://b.test');
  });

  it('NEXT_PUBLIC_ 嵌套写法也认', () => {
    const config = resolveConfig({
      NEXT_PUBLIC: { API_BASE_URL: 'http://c.test' },
    });

    expect(config.identityUrl).toBe('http://c.test');
  });

  it('PUBLIC_ 嵌套写法也认', () => {
    const config = resolveConfig({ PUBLIC: { API_BASE_URL: 'http://d.test' } });

    expect(config.identityUrl).toBe('http://d.test');
  });

  it('去掉末尾斜杠', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: 'http://e.test/',
    });

    expect(config.identityUrl).toBe('http://e.test');
  });

  it('空串当作没配', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: '   ',
      IDENTITY_URL: 'http://f.test',
    });

    expect(config.identityUrl).toBe('http://f.test');
  });

  it('development 默认开放注册', () => {
    const config = resolveConfig({ DEPLOYMENT_MODE: 'development' });

    expect(config.mode).toBe('development');
    expect(config.registration).toBe('open');
  });

  it('hosted 默认邀请注册', () => {
    const config = resolveConfig({ DEPLOYMENT_MODE: 'hosted' });

    expect(config.mode).toBe('hosted');
    expect(config.registration).toBe('invite');
  });

  it('认不出来的形态退回 development', () => {
    const config = resolveConfig({ DEPLOYMENT_MODE: 'wat' });

    expect(config.mode).toBe('development');
  });

  it('注册模式可以显式指定', () => {
    const config = resolveConfig({
      DEPLOYMENT_MODE: 'hosted',
      REGISTRATION_MODE: 'open',
    });

    expect(config.registration).toBe('open');
  });

  it('认不出来的注册模式退回形态的默认值', () => {
    const config = resolveConfig({
      DEPLOYMENT_MODE: 'hosted',
      REGISTRATION_MODE: 'wat',
    });

    expect(config.registration).toBe('invite');
  });

  it('auth 地址跟 identity 地址分开', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: 'http://identity.test',
      SCHOLARSPACE_AUTH_URL: 'http://auth.test',
    });

    expect(config.identityUrl).toBe('http://identity.test');
    expect(config.authUrl).toBe('http://auth.test');
  });

  it('没有 browserApiUrl 就直连 identity', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: 'http://identity.test',
    });

    expect(browserBaseUrl(config)).toBe('http://identity.test');
  });

  it('有 browserApiUrl 就走本站代理', () => {
    const config = resolveConfig({
      NEXT_PUBLIC_API_BASE_URL: 'http://identity.test',
      NEXT_PUBLIC_SITE_API_URL: 'http://site.test/api',
    });

    expect(browserBaseUrl(config)).toBe('http://site.test/api');
  });

  it('部署形态列表是三个', () => {
    expect(DEPLOYMENT_MODES).toEqual(['development', 'hosted', 'self-hosted']);
  });

  it('注册模式列表是三个', () => {
    expect(REGISTRATION_MODES).toEqual(['open', 'invite', 'closed']);
  });
});

describe('配置来源的类型', () => {
  it('能接受空的来源', () => {
    const source: ConfigSource = {};

    expect(resolveConfig(source).identityUrl).toBe('http://127.0.0.1:8002');
  });
});
