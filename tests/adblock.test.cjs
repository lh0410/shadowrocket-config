const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const hupuScriptSource = fs.readFileSync(path.join(__dirname, '../scripts/hupu-adblock.js'), 'utf8');

function runHupuScript({ url, response }) {
  let doneArg = null;
  const context = {
    $request: { url },
    ...(response !== undefined ? { $response: response } : {}),
    $done(arg) {
      doneArg = arg;
    }
  };
  vm.runInNewContext(hupuScriptSource, context);
  return doneArg == null ? doneArg : JSON.parse(JSON.stringify(doneArg));
}

test('all sgmodule files declare matching top #!date and #!desc update timestamps', () => {
  const dir = path.join(__dirname, '../modules');
  const files = fs.readdirSync(dir).filter(name => name.endsWith('.sgmodule'));
  assert(files.length >= 3, 'should check all repository modules');
  for (const name of files) {
    const text = fs.readFileSync(path.join(dir, name), 'utf8');
    const dateMatch = text.match(/^#!date=(\d{4}-\d{2}-\d{2} \d{2}:\d{2})$/m);
    assert(dateMatch, `${name} should include a formatted #!date timestamp`);
    assert(text.includes(`（更新：${dateMatch[1]}）`), `${name} #!desc should display the same update timestamp`);
  }
});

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
    'DOMAIN,ad.12306.cn,DIRECT',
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

  assert(module.includes('URL-REGEX,^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/interfaceAd\\/getOther\\/v\\d+(?:\\?|$),DIRECT\n'));
  assert(module.includes('URL-REGEX,^https:\\/\\/goblin\\.hupu\\.com\\/\\d+\\/[\\d.]+\\/reward-free-ad\\/popup(?:\\?|$),REJECT-200\n'));

  assert(module.includes('[Map Local]\n'));
  assert(module.includes('[Body Rewrite]\n'));
  assert(module.includes('edith\\.xiaohongshu\\.com\\/api\\/sns\\/v\\d+\\/(homefeed|localfeed)'));
  const scripts = module.split('\n').filter(line => line.includes('script-path='));
  const smzdmScripts = scripts.filter(line => line.includes('/Scripts/smzdm/'));
  const hupuScripts = scripts.filter(line => line.includes('/scripts/hupu-adblock.js'));
  assert.equal(smzdmScripts.length, 13);
  assert.equal(hupuScripts.length, 2);
  assert(smzdmScripts.every(line => line.includes('type=http-response,')));
  assert(hupuScripts.some(line => line.includes('type=http-request,')));
  assert(hupuScripts.some(line => line.includes('type=http-response,')));
  assert.equal(new Set(scripts.map(line => line.split(' = ', 1)[0])).size, scripts.length);

  const hostname = module.match(/^hostname = %APPEND% (.+)$/m)[1];
  assert.deepEqual(hostname.split(', '), [
    'homepage-api.smzdm.com', 'haojia-api.smzdm.com', 'app-api.smzdm.com', 'user-api.smzdm.com',
    'article-api.smzdm.com', 'qianbao.smzdm.com', 's-api.smzdm.com', 'haojia.m.smzdm.com',
    'goblin.hupu.com', 'edith.xiaohongshu.com', 'zoom.earth'
  ]);
});

test('Zoom Earth mobile layout skips ad initialization and frees the footer space', () => {
  const html = '<body class="mobile-footer">\n\t<main class="layer-satellite ui-blur"><section id="map">';
  for (const file of ['adblock.sgmodule', 'walter-merged.sgmodule']) {
    const source = fs.readFileSync(path.join(__dirname, '../modules', file), 'utf8');
    const rule = source.split(/\r?\n/).find(line => line.startsWith('http-response ') && line.includes('zoom\\.earth'));
    const [, url, pattern, replacement] = rule.split(' ');
    assert.match('https://zoom.earth/?lang=zh', new RegExp(url));
    assert.doesNotMatch('https://zoom.earth/assets/js/app.js', new RegExp(url));
    assert.doesNotMatch('https://tiles.zoom.earth/', new RegExp(url));
    const rewrite = body => body.replace(new RegExp(pattern, 'g'), replacement);
    const expected = '<body>\n\t<main class="ui-ad-none layer-satellite ui-blur"><section id="map">';
    assert.equal(rewrite(html), expected);
    assert.equal(rewrite(expected), expected);
    const desktop = html.replace('mobile-footer', 'desktop');
    assert.equal(rewrite(desktop), desktop);
  }
});

test('hupu-adblock returns native no-ad JSON for interfaceAd/getOther requests', () => {
  const res = runHupuScript({
    url: 'https://goblin.hupu.com/3/8.2.70/interfaceAd/getOther/v3?_os=2&cid=92794628&pid=999'
  });
  assert.equal(res.response.status, 200);
  assert.equal(res.response.headers['Content-Type'], 'application/json; charset=utf-8');
  const body = JSON.parse(res.response.body);
  assert.equal(body.ad_code, -41);
  assert.equal(body.show_type, 0);
  assert.deepEqual(body.ads, []);
  assert.equal(typeof body.stage_timestamp_map.serverAccept, 'number');
  assert.equal(typeof body.stage_timestamp_map.serverEnd, 'number');
});

test('hupu-adblock zeroes splash boot timeouts in config/app responses without breaking other fields', () => {
  const input = {
    code: 1,
    message: 'ok',
    data: {
      ylh_sdk_timeout_boot: 800,
      xm_timeout_boot: 800,
      tt_timeout_boot: 1800,
      gdt_timeout_boot: 1500,
      boot_pre_timeout: 3600,
      ylh_sdk_timeout_flow: 800,
      keep_flag: true
    }
  };
  const res = runHupuScript({
    url: 'https://goblin.hupu.com/3/8.2.70/config/app?_os=2&app_version=8.2.70',
    response: { status: 200, body: JSON.stringify(input) }
  });
  const updated = JSON.parse(res.body);
  assert.equal(updated.data.ylh_sdk_timeout_boot, 0);
  assert.equal(updated.data.xm_timeout_boot, 0);
  assert.equal(updated.data.tt_timeout_boot, 0);
  assert.equal(updated.data.gdt_timeout_boot, 0);
  assert.equal(updated.data.boot_pre_timeout, 0);
  assert.equal(updated.data.ylh_sdk_timeout_flow, 800);
  assert.equal(updated.data.keep_flag, true);

  const invalid = runHupuScript({
    url: 'https://goblin.hupu.com/3/8.2.70/config/app?_os=2',
    response: { status: 200, body: 'not-json' }
  });
  assert.deepEqual(invalid, {});
});
