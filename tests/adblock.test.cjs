const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

test('the adblock module routes the JD CDN directly and applies the SMZDM and Hupu filters', () => {
  const module = fs.readFileSync(path.join(__dirname, '../modules/adblock.sgmodule'), 'utf8');
  const dateMatch = module.match(/^#!date=(\d{4}-\d{2}-\d{2} \d{2}:\d{2})$/m);
  assert(dateMatch, 'module should include a formatted #!date timestamp');
  assert(module.includes(`（更新：${dateMatch[1]}）`), '#!desc should display the same update timestamp');

  const domainRules = module.match(/^(?:DOMAIN-SUFFIX|DOMAIN),.*$/gm);
  const directRules = domainRules.filter(rule => rule.endsWith(',DIRECT'));
  const rejectRules = domainRules.filter(rule => rule.endsWith(',REJECT'));

  assert.deepEqual(directRules, [
    'DOMAIN,dgstatic.jd.com,DIRECT',
    'DOMAIN,goblin.hupu.com,DIRECT'
  ]);
  assert.equal(rejectRules.length, 14);
  assert.deepEqual(rejectRules.slice(0, 4), [
    'DOMAIN-SUFFIX,pangolin-sdk-toutiao.com,REJECT',
    'DOMAIN-SUFFIX,pangolin-sdk-toutiao1.com,REJECT',
    'DOMAIN-SUFFIX,pangolin-sdk-toutiao-b.com,REJECT',
    'DOMAIN,sdk.adhuanxiao.com,REJECT'
  ]);
  assert(!rejectRules.some(rule => rule.includes('dgstatic.jd.com')));

  // 虎扑广告接口直连走本地映射、弹窗精准拦截，且穿山甲 API 200 拦截位于域名 TCP REJECT 之前
  const hupuAdDirect = 'URL-REGEX,^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/interfaceAd\\/getOther\\/v\\d+(?:\\?|$),DIRECT';
  const hupuPopupReject = 'URL-REGEX,^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/reward-free-ad\\/popup(?:\\?|$),REJECT-200';
  const pangolinApiReject200 = 'URL-REGEX,^https?:\\/\\/api-access\\.pangolin-sdk-toutiao(?:1|-b)?\\.com\\/,REJECT-200';

  assert(module.includes(`${hupuAdDirect}\n`));
  assert(module.includes(`${hupuPopupReject}\n`));
  assert(module.includes(`${pangolinApiReject200}\n`));
  assert(module.indexOf(hupuAdDirect) < module.indexOf('DOMAIN,goblin.hupu.com,DIRECT'));
  assert(module.indexOf(pangolinApiReject200) < module.indexOf('DOMAIN-SUFFIX,pangolin-sdk-toutiao.com,REJECT'));

  assert(module.includes('[Map Local]\n'));
  const hupuMapPrefix = '^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/interfaceAd\\/getOther\\/v\\d+(?:\\?|$) ';
  const hupuMapLine = module.split('\n').find(line => line.startsWith(hupuMapPrefix));
  assert(hupuMapLine, 'Hupu Map Local rule should exist');
  const hupuMapData = hupuMapLine.match(/data-type=base64 data="([^"]+)" header="Content-Type:application\/json"$/);
  assert(hupuMapData, 'Hupu Map Local rule should return base64 JSON');
  assert.deepEqual(JSON.parse(Buffer.from(hupuMapData[1], 'base64').toString('utf8')), {
    ad_code: -41,
    show_type: 0,
    ads: []
  });

  // 校验正则能够准确匹配虎扑与穿山甲真实请求 URL
  assert(new RegExp('^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/interfaceAd\\/getOther\\/v\\d+(?:\\?|$)')
    .test('https://goblin.hupu.com/3/8.2.70/interfaceAd/getOther/v3?_os=2&cid=92794628&pid=999'));
  assert(new RegExp('^https?:\\/\\/api-access\\.pangolin-sdk-toutiao(?:1|-b)?\\.com\\/')
    .test('https://api-access.pangolin-sdk-toutiao1.com/api/ad/union/sdk/settings/?aid=5000546'));

  const scripts = module.split('\n').filter(line => line.includes('script-path='));
  assert.equal(scripts.length, 13);
  assert(scripts.every(line => line.includes('type=http-response,') && line.includes('/Scripts/smzdm/')));
  assert.equal(new Set(scripts.map(line => line.split(' = ', 1)[0])).size, scripts.length);

  const hostname = module.match(/^hostname = %APPEND% (.+)$/m)[1];
  assert.deepEqual(hostname.split(', '), [
    'homepage-api.smzdm.com', 'haojia-api.smzdm.com', 'app-api.smzdm.com', 'user-api.smzdm.com',
    'article-api.smzdm.com', 'qianbao.smzdm.com', 's-api.smzdm.com', 'haojia.m.smzdm.com',
    'goblin.hupu.com',
    'api-access.pangolin-sdk-toutiao.com', 'api-access.pangolin-sdk-toutiao1.com', 'api-access.pangolin-sdk-toutiao-b.com'
  ]);
});
