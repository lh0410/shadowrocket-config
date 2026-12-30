const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = name => fs.readFileSync(__dirname + '/../' + name, 'utf8');
const script = new vm.Script(read('scripts/xiaohongshu-adblock.js'));
const patterns = read('modules/walter-merged.sgmodule').split('\n')
  .filter(line => line.includes('/scripts/xiaohongshu-adblock.js'))
  .map(line => new RegExp(line.split('pattern=')[1].split(',')[0]));
const url = 'https://cdn.example/video?token=a&sign=b';
const media = { stream: { h265: [{ master_url: url }] } };

function session() {
  const storage = new Map();
  const store = { read: k => storage.get(k), write: (s, k) => storage.set(k, s) };
  return (path, data, host = 'edith', options = {}) => {
    const target = 'https://' + host + '.xiaohongshu.com:443/api/sns/' + path + '/?a=b';
    assert.equal(patterns.filter(re => re.test(target)).length, 1, target);
    const body = JSON.stringify({ code: 0, data });
    const results = [];
    script.runInNewContext({
      $request: { url: target }, $response: { status: 200, body },
      $persistentStore: store, $done: result => results.push(result), ...options,
    });
    assert.equal(results.length, 1);
    return results[0].body ? JSON.parse(results[0].body).data : data;
  };
}

test('小红书图片与实况使用对应文件完整链接，保留其他功能开关', () => {
  const run = session();
  const note = {
    media_save_config: { disable_save: true }, function_switch: [{ type: 'share', enable: false }],
    images_list: [{ live_photo_file_id: 'a', live_photo: { media } }],
  };
  for (const path of ['v1/note/imagefeed', 'v2/note/feed']) {
    const result = run(path, [{ note_list: [note] }])[0].note_list[0];
    assert.equal(result.media_save_config.disable_watermark, true);
    assert.equal(result.media_save_config.disable_save, false);
    assert.deepEqual(result.function_switch, note.function_switch);
  }
  const data = { datas: [{ file_id: 'a', url: 'old?sign=1' }, { file_id: 'b', url: 'keep' }] };
  assert.deepEqual(run('v1/note/live_photo/save', data).datas.map(x => x.url), [url, 'keep']);
});

test('小红书视频下载入口去重并按笔记匹配，缓存失效时放行', () => {
  const run = session();
  const path = 'v10/note/video/save';
  const note = { id: '42', video_info_v2: { media }, share_info: { function_entries: [{ type: 'share' }] },
    function_switch: [{ type: 'video_download', enable: false }] };
  const first = run('v3/note/videofeed', [note]);
  const [result] = run('v4/note/videofeed', first, 'rec');
  assert.deepEqual(result.share_info.function_entries.map(x => x.type), ['video_download', 'share']);
  assert.equal(result.function_switch[0].enable, true);
  const data = { note_id: '42', disable: true, msg: 'disabled' };
  assert.deepEqual(run(path, data, 'www'), { note_id: '42', disable: false, download_url: url, status: 2 });
  const other = { ...data, note_id: '43' };
  assert.equal(run(path, other), other);
  assert.equal(run(path, data, 'edith', { Date: { now: () => Date.now() + 1801000 } }), data);
  assert.equal(run(path, data, 'edith', { $response: { status: 200, body: JSON.stringify({ code: 1, data }) } }), data);
});

test('小红书评论与回复实况支持字符串和对象，保留评论原文', () => {
  const run = session();
  const pictures = [{ video_id: 'bad', video_info: '{' }, { video_id: 'a', video_info: JSON.stringify(media) }];
  const comments = [{ pictures, content: '原文', sub_comments: [{ pictures: [{ video_id: 'b', video_info: media }] }] }];
  const data = { comments };
  assert.equal(run('v5/note/comment/list', data), data);
  for (const id of ['a', 'b', 'bad']) {
    const video = { video_id: id, video_url: 'old' };
    assert.equal(run('v1/interaction/comment/video/download', { video }).video.video_url, id === 'bad' ? 'old' : url);
  }
});

test('小红书保存脚本不匹配首页、搜索、关注和其他域名', () => {
  for (const path of ['v6/homefeed', 'v3/localfeed', 'v4/followfeed', 'v10/search/notes']) {
    assert.ok(!patterns.some(re => re.test('https://edith.xiaohongshu.com/api/sns/' + path)));
  }
  assert.ok(!patterns.some(re => re.test('https://example.com/api/sns/v4/note/videofeed')));
});
