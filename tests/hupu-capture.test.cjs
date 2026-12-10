const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const scriptPath = path.join(__dirname, '../scripts/hupu-capture.js');
const modulePath = path.join(__dirname, '../modules/hupu-capture.sgmodule');
const scriptSource = fs.readFileSync(scriptPath, 'utf8');

function runCapture({ url, status = 200, body = '' }) {
  const logs = [];
  let doneArg = null;
  const context = {
    $request: { url },
    $response: { status, body },
    $done(arg) {
      doneArg = arg;
    },
    console: {
      log(line) {
        logs.push(String(line));
      }
    }
  };
  vm.runInNewContext(scriptSource, context);
  return { logs, doneArg: doneArg == null ? doneArg : JSON.parse(JSON.stringify(doneArg)) };
}

test('hupu-capture module allows goblin.hupu.com directly and enables MITM response capture', () => {
  const module = fs.readFileSync(modulePath, 'utf8');
  const dateMatch = module.match(/^#!date=(\d{4}-\d{2}-\d{2} \d{2}:\d{2})$/m);
  assert(dateMatch, 'module should include #!date timestamp');
  assert(module.includes(`（更新：${dateMatch[1]}）`), '#!desc should include matching update timestamp');
  assert(module.includes('DOMAIN,goblin.hupu.com,DIRECT\n'));
  assert(module.includes('type=http-response,'));
  assert(module.includes('scripts/hupu-capture.js'));
  assert(module.includes('hostname = %APPEND% goblin.hupu.com'));
});

test('hupu-capture logs sanitized endpoint, ad summary and response body without modifying response', () => {
  const body = JSON.stringify({
    status: 200,
    result: {
      adLaunchTimeout: 3,
      splashConfig: { open: 1, timeout: 3000 },
      normalField: 'keep'
    }
  });
  const { logs, doneArg } = runCapture({
    url: 'https://goblin.hupu.com/3/8.2.70/config/app?_os=2&app_version=8.2.70&client=SECRET&sign=SIG',
    status: 200,
    body
  });

  assert.deepEqual(doneArg, {});
  const joined = logs.join('\n');
  assert(joined.includes('[hupu-meta]'));
  assert(joined.includes('[hupu-summary]'));
  assert(joined.includes('[hupu-body]'));
  assert(joined.includes('/3/8.2.70/config/app?_os=2&app_version=8.2.70'));
  assert(!joined.includes('SECRET'));
  assert(!joined.includes('SIG'));
  assert(joined.includes('adLaunchTimeout'));
  assert(joined.includes('splashConfig'));
});

test('hupu-capture captures interfaceAd/getOther/v3 with pid and ignores unrelated URLs', () => {
  const hit = runCapture({
    url: 'https://goblin.hupu.com/3/8.2.70/interfaceAd/getOther/v3?_os=2&cid=92794628&pid=999',
    body: JSON.stringify({ ad_code: 0, ads: [{ id: 1 }] })
  });
  assert.deepEqual(hit.doneArg, {});
  assert(hit.logs.some(line => line.includes('/3/8.2.70/interfaceAd/getOther/v3?_os=2&pid=999')));

  const miss = runCapture({
    url: 'https://goblin.hupu.com/3/8.2.70/config/reportppas',
    body: '{}'
  });
  assert.deepEqual(miss.doneArg, {});
  assert.equal(miss.logs.length, 0);
});
