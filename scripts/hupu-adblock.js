(() => {
  "use strict";

  const AD_PATTERN =
    /^https:\/\/goblin\.hupu\.com\/\d+\/[\d.]+\/interfaceAd\/getOther\/v\d+(?:\?|$)/i;
  const CONFIG_PATTERN =
    /^https:\/\/goblin\.hupu\.com\/\d+\/[\d.]+\/config\/app(?:\?|$)/i;
  const BOOT_TIMEOUT_KEYS = [
    "ylh_sdk_timeout_boot",
    "xm_timeout_boot",
    "tt_timeout_boot",
    "gdt_timeout_boot",
    "boot_pre_timeout",
  ];

  const request = typeof $request === "undefined" ? null : $request;
  const response = typeof $response === "undefined" ? null : $response;
  const url = request && typeof request.url === "string" ? request.url : "";

  // http-request 阶段：广告接口直接秒回虎扑服务端原版无广告结构，避免下载大包或触发第三方 SDK
  if (!response && AD_PATTERN.test(url)) {
    const now = Date.now();
    $done({
      response: {
        status: 200,
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify({
          ad_code: -41,
          show_type: 0,
          ads: [],
          stage_timestamp_map: {
            serverEnd: now,
            serverAccept: now,
          },
        }),
      },
    });
    return;
  }

  // http-response 阶段：将 config/app 中的开屏广告超时清零，缩短客户端开屏等待
  if (response && CONFIG_PATTERN.test(url) && typeof response.body === "string" && response.body) {
    try {
      const parsed = JSON.parse(response.body);
      const data = parsed && typeof parsed.data === "object" && parsed.data !== null ? parsed.data : null;
      if (data) {
        let changed = false;
        for (const key of BOOT_TIMEOUT_KEYS) {
          if (typeof data[key] === "number" && data[key] !== 0) {
            data[key] = 0;
            changed = true;
          }
        }
        if (changed) {
          $done({ body: JSON.stringify(parsed) });
          return;
        }
      }
    } catch {
      // 响应体非 JSON 时保持原样放行
    }
  }

  $done({});
})();
