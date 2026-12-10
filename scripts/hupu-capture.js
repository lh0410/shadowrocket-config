(() => {
  "use strict";

  const TARGET_PATTERN =
    /^https:\/\/goblin\.hupu\.com\/\d+\/[\d.]+\/(?:config\/app|toutiao\/app|interfaceAd\/getOther\/[^?]+)(?:\?|$)/i;
  const AD_KEY_PATTERN =
    /ad|splash|launch|boot|open|timeout|skip|sdk|gdt|csj|toutiao|pangolin|pid|999|popup/i;
  const CHUNK_SIZE = 400;
  const MAX_SUMMARY_ITEMS = 120;

  // 提取用于定位接口的脱敏路径，避免日志中暴露设备标识或签名参数
  function getSafeEndpoint(rawUrl) {
    const match = rawUrl.match(/^https:\/\/goblin\.hupu\.com(\/[^?]+)(?:\?(.*))?$/i);
    if (!match) return rawUrl;
    const path = match[1];
    const query = match[2] || "";
    const kept = [];
    for (const part of query.split("&")) {
      const [key, value] = part.split("=");
      if (key === "pid" || key === "app_version" || key === "_os") {
        kept.push(`${key}=${value || ""}`);
      }
    }
    return kept.length ? `${path}?${kept.join("&")}` : path;
  }

  // 分段输出长文本，避免单行过长被小火箭日志截断
  function logChunked(tag, payload) {
    const text = typeof payload === "string" ? payload : JSON.stringify(payload);
    const chunks = text.match(new RegExp(`.{1,${CHUNK_SIZE}}`, "gsu")) || [""];
    if (chunks.length === 1) {
      console.log(`${tag} ${chunks[0]}`);
      return;
    }
    const id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 6);
    chunks.forEach((chunk, index) => {
      console.log(`${tag} ${id} ${index + 1}/${chunks.length} ${chunk}`);
    });
  }

  // 从较大的 JSON 响应中提取开屏与广告相关的键值摘要，便于快速定位配置项
  function extractAdSummary(data) {
    const hits = [];
    const stack = [{ path: "$", value: data }];
    while (stack.length && hits.length < MAX_SUMMARY_ITEMS) {
      const { path, value } = stack.pop();
      if (!value || typeof value !== "object") continue;

      if (Array.isArray(value)) {
        const limit = Math.min(value.length, 20);
        for (let i = limit - 1; i >= 0; i--) {
          stack.push({ path: `${path}[${i}]`, value: value[i] });
        }
        continue;
      }

      const keys = Object.keys(value);
      for (let i = keys.length - 1; i >= 0; i--) {
        const key = keys[i];
        const child = value[key];
        const childPath = `${path}.${key}`;
        if (AD_KEY_PATTERN.test(key)) {
          if (child === null || typeof child !== "object") {
            hits.push({ path: childPath, value: child });
          } else if (Array.isArray(child)) {
            hits.push({ path: childPath, type: `array(${child.length})` });
            stack.push({ path: childPath, value: child });
          } else {
            hits.push({ path: childPath, keys: Object.keys(child).slice(0, 20) });
            stack.push({ path: childPath, value: child });
          }
        } else if (child && typeof child === "object") {
          stack.push({ path: childPath, value: child });
        }
      }
    }
    return hits;
  }

  try {
    const request = typeof $request === "undefined" ? null : $request;
    const response = typeof $response === "undefined" ? null : $response;
    const url = request && request.url;
    if (typeof url !== "string" || !TARGET_PATTERN.test(url)) return;

    const endpoint = getSafeEndpoint(url);
    const status = response && response.status != null ? response.status : "UNKNOWN";
    const body = response && typeof response.body === "string" ? response.body : "";

    logChunked("[hupu-meta]", {
      endpoint,
      status,
      bodyLength: body.length,
    });

    if (body) {
      try {
        const parsed = JSON.parse(body);
        const topKeys =
          parsed && typeof parsed === "object" && !Array.isArray(parsed)
            ? Object.keys(parsed)
            : [];
        const adSummary = extractAdSummary(parsed);
        logChunked("[hupu-summary]", { endpoint, topKeys, adSummary });
      } catch {
        // 非 JSON 响应直接走原文分段输出
      }

      // 完整响应体按上限 40000 字符分段记录，防止单次过大冲掉日志缓冲
      const truncated = body.length > 40000;
      logChunked("[hupu-body]", {
        endpoint,
        truncated,
        body: truncated ? body.slice(0, 40000) : body,
      });
    }
  } finally {
    $done({});
  }
})();
