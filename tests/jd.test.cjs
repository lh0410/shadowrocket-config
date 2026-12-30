const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const read = file => fs.readFileSync(__dirname + '/../' + file, 'utf8');
const script = new vm.Script(read('scripts/jd-adblock.js'));
const moduleText = read('modules/jd-enhanced.sgmodule');
const pattern = new RegExp(moduleText.match(/pattern=([^,]+)/)[1]);
const api = 'https://api.m.jd.com/client.action?client=iphone&functionId=';
function run(id, body, status = 200) {
  const results = [];
  script.runInNewContext({
    $request: { url: api + id }, $response: { body, status },
    $done: result => results.push(result), atob, btoa,
  });
  assert.equal(results.length, 1);
  return results[0].body ?? body;
}

test('京东增强默认关闭，订单、支付、物流、登录、商品详情不匹配', () => {
  for (const file of ['adblock', 'walter-merged']) {
    assert.doesNotMatch(read('modules/' + file + '.sgmodule'), /\bapi\.m\.jd\.com\b|jd-adblock\.js/);
  }
  const body = '{"images":[1],"floorList":[{"type":"float"}]}';
  for (const id of ['myOrderInfo', 'orderTrackBusiness', 'cashier', 'pay', 'login', 'productDetail', 'startPay']) {
    assert.doesNotMatch(api + id, pattern);
    assert.equal(run(id, body), body);
  }
  assert.equal(run('start&functionId=pay', body), body);
  assert.equal(run('start', body, 500), body);
  assert.equal(run('start', 'bad data'), 'bad data');
  const failed = '{"code":1,"images":[1]}';
  assert.equal(run('start', failed), failed);
});

test('开屏与首页分开处理，保留常买、消息、HTTPDNS 和普通图片', () => {
  assert.match(api + 'start&x=1', pattern);
  assert.match(api + 'getTabHomeInfo', pattern);
  const keep = [{ mId: 'buyOften' }, { mId: 'noticeFloor' }, { mId: 'unknown' }];
  const data = { images: [1], showTimesDaily: '3', floors: [...keep, { mId: 'banner' }],
    floorList: [{ type: 'float' }, { type: 'item' }], JDHttpToolKit: { httpdns: { httpdns: 1 } } };
  const body = JSON.stringify(data);
  assert.deepEqual(JSON.parse(run('getSplash', body)), { ...data, images: [], showTimesDaily: '0' });
  assert.deepEqual(JSON.parse(run('getTabHomeInfo', body)), { ...data, floors: keep, floorList: [{ type: 'item' }] });
  const encoded = Buffer.from('{"images":[1],"name":"测试"}').toString('base64');
  const result = JSON.parse(run('startup', JSON.stringify({ data: encoded })));
  assert.deepEqual(JSON.parse(Buffer.from(result.data, 'base64').toString()), { images: [], name: '测试' });
});
