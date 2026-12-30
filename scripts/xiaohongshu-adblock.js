// 保存接口和字段参考 https://github.com/Reukix/ukix/blob/main/js/adblock/xiaohongshu.js
(() => {
  "use strict";

  const key = "walter.xhs.media.v1";
  const now = Date.now();
  const list = value => Array.isArray(value) ? value : [];
  const object = value => value && typeof value === "object" && !Array.isArray(value);
  const validId = value => (typeof value === "string" && value.length > 0) || Number.isSafeInteger(value);
  const validUrl = url => typeof url === "string" && /^https?:\/\/[^\s]+$/i.test(url);

  // 只缓存近期的媒体 ID 和完整播放地址，避免混用不同笔记或拼接签名参数。
  function read() {
    try {
      const rows = JSON.parse($persistentStore.read(key) || "[]");
      return list(rows).filter(row => row && row.expires > now && validUrl(row.url));
    } catch (_) {
      return [];
    }
  }

  function transform(path, data) {
    const pending = new Map();
    function remember(kind, id, media) {
      if (!validId(id)) return;
      const stream = media?.stream;
      const url = [...list(stream?.h265), ...list(stream?.h264)].find(x => validUrl(x?.master_url))?.master_url;
      if (url) pending.set(kind + id, { id: kind + id, url, expires: now + 30 * 60 * 1000 });
    }

    if (path.endsWith("/save") || path.endsWith("/download")) {
      const rows = read();
      const lookup = (kind, id) => validId(id) && rows.find(row => row.id === kind + id)?.url;
      if (path === "v10/note/video/save") {
        const url = lookup("video:", data.note_id);
        if (url) {
          data.download_url = url;
          if (data.disable === true) {
            data.disable = false;
            data.status = 2;
            delete data.msg;
          }
        }
      } else if (path === "v1/note/live_photo/save") {
        for (const photo of list(data.datas)) {
          const url = lookup("photo:", photo?.file_id);
          if (url) photo.url = url;
        }
      } else if (path === "v1/interaction/comment/video/download") {
        const url = lookup("comment:", data.video?.video_id);
        if (url) data.video.video_url = url;
      }
      return;
    }

    function collectComment(comment) {
      for (const picture of list(comment?.pictures)) {
        let media = picture?.video_info;
        if (typeof media === "string") {
          try { media = JSON.parse(media); } catch (_) { continue; }
        }
        remember("comment:", picture?.video_id, media);
      }
    }

    function prepare(note) {
      if (!object(note) || (note.model_type && note.model_type !== "note")) return;
      if (object(note.media_save_config)) {
        Object.assign(note.media_save_config, {
          disable_save: false, disable_watermark: true, disable_weibo_cover: true,
        });
      }
      for (const entry of list(note.function_switch)) {
        if (entry?.enable === false && /^(?:save|download|video_download|save_image|save_video|image_download)$/.test(entry.type || entry.name)) {
          entry.enable = true;
          entry.reason = "";
        }
      }
      const video = note.video_info_v2?.media || note.video_info?.media;
      if (video || note.type === "video" || path.endsWith("/videofeed")) {
        remember("video:", note.id || note.note_id, video);
        const entries = note.share_info?.function_entries;
        if (Array.isArray(entries)) {
          const button = entries.find(e => e?.type === "video_download") || { type: "video_download" };
          note.share_info.function_entries = [button, ...entries.filter(e => e?.type !== "video_download")];
        }
      }
      for (const image of list(note.images_list)) {
        remember("photo:", image?.live_photo_file_id, image?.live_photo?.media);
      }
    }

    if (path === "v5/note/comment/list") {
      for (const comment of list(data.comments)) {
        collectComment(comment);
        for (const reply of list(comment?.sub_comments)) collectComment(reply);
      }
    } else {
      for (const group of list(data)) {
        if (Array.isArray(group?.note_list)) group.note_list.forEach(prepare);
        else prepare(group);
      }
    }
    if (pending.size) {
      const rows = [...pending.values(), ...read().filter(row => !pending.has(row.id))];
      try { $persistentStore.write(JSON.stringify(rows.slice(0, 80)), key); } catch (_) {}
    }
  }

  let result = {};
  try {
    const match = /^https:\/\/(?:edith|www|rec)\.xiaohongshu\.com(?::443)?\/api\/sns\/([^?#]+?)(?:\/)?(?:\?|$)/.exec($request.url);
    if (match && Number($response.status || $response.statusCode || 200) === 200) {
      const obj = JSON.parse($response.body);
      if (obj?.data && obj.success !== false && (obj.code == null || Number(obj.code) === 0)) {
        const before = JSON.stringify(obj);
        transform(match[1], obj.data);
        const body = JSON.stringify(obj);
        if (body !== before) result = { body };
      }
    }
  } catch (_) {
    // 非 JSON 或响应结构变化时保留原响应。
  }
  $done(result);
})();
