(() => {
  "use strict";

  // 广告位与内容过滤参考墨鱼 @ddgksf2013 https://ddgksf2013.top/rewrite/HuPuAds.conf V1.0.2
  const AD_PATTERN = /^https:\/\/goblin\.hupu\.com\/(?:[^/?#]+\/)*interfaceAd\/getOther\/v\d+(?:\.\d+)*(?:\?|$)/;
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

  if (!response || typeof response.body !== "string" || !response.body) return $done({});

  const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
  const isAdLink = link => typeof link === "string" && link.startsWith("huputiyu://ad/");
  let changed = false;

  function removeFields(obj, fields) {
    for (const key of fields) {
      if (Object.prototype.hasOwnProperty.call(obj, key)) {
        delete obj[key];
        changed = true;
      }
    }
  }

  function filterList(obj, key, isAd) {
    if (!isObject(obj) || !Array.isArray(obj[key])) return;
    const kept = obj[key].filter(item => !isAd(item));
    if (kept.length !== obj[key].length) {
      obj[key] = kept;
      changed = true;
    }
  }

  function clearList(obj, key) {
    if (isObject(obj) && Array.isArray(obj[key]) && obj[key].length) {
      obj[key] = [];
      changed = true;
    }
  }

  function cleanConfig(data) {
    for (const key of BOOT_TIMEOUT_KEYS) {
      if (typeof data[key] === "number" && data[key] !== 0) {
        data[key] = 0;
        changed = true;
      }
    }
    clearList(data, "searchtext_pids");
    if (!Array.isArray(data.page_pid)) return;
    for (const page of data.page_pid) {
      if (!isObject(page)) continue;
      removeFields(page, [
        "floating", "poster", "live_banner", "feed", "dialog", "banner", "reward",
        "reward_list", "common_interstitial", "interstitial", "background", "animation",
      ]);
      clearList(page.boot, "tt_slotId_list");
      clearList(page.boot, "ylh_slotId_list");
    }
  }

  let body;
  try {
    body = JSON.parse(response.body);
  } catch {
    return $done({});
  }
  if (!isObject(body)) return $done({});
  const { data, result } = body;
  const path = url.split("?")[0];
  if (path.startsWith("https://goblin.hupu.com/")) {
    if (path.endsWith("/config/app") && isObject(data)) {
      cleanConfig(data);
    } else if (path.endsWith("/reward-free-ad/popup") && isObject(data) && data.showPopup === true) {
      data.showPopup = false;
      changed = true;
    } else if (path.endsWith("/interfaceAd/getOther/batch") && Array.isArray(body.ads)
      && (body.ads.length || body.ad_code === 1)) {
      body.ads = [];
      body.ad_code = -41;
      changed = true;
    }
  } else if (path.startsWith("https://bbs.mobileapi.hupu.com/")) {
    if (/\/recommend\/v\d+(?:\.\d+)*\/getRecommendList$/.test(path) && isObject(result)) {
      removeFields(result, ["ad_poster", "ad_inside_pop"]);
      clearList(result, "ad_flow");
    } else if (path.endsWith("/lego/data")) {
      filterList(data, "cards", item => item && item.code === "advertisement");
    }
  } else if (path.startsWith("https://games.mobileapi.hupu.com/") && isObject(result)) {
    if (/\/device\/v\d+(?:\.\d+)*\/nav\/content$/.test(path) && Array.isArray(result.components)) {
      filterList(result, "components", item => item && item.code === "adBanner");
      for (const item of result.components) {
        filterList(item && item.data, "eventInfo", event => event && isAdLink(event.jumpLink));
      }
    } else if (/\/news\/(?:recommendNewsCommonList|newsCommonList)$/.test(path)) {
      filterList(result, "newsCommonItems", item => item && item.data && isAdLink(item.data.linkUrl));
    }
  }

  $done(changed ? { body: JSON.stringify(body) } : {});
})();
