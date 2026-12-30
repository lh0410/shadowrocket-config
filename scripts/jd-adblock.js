// 可选模块，仅处理开屏和首页。接口及楼层字段参考 Reukix/ukix 的 JD 模块。
(() => {
  "use strict";
  const splash = new Set(["start", "startup", "getSplash"]);
  const home = new Set(["getTabHomeInfo", "welcomeHome"]);
  const ads = new Set(["banner", "bannerFloor", "bigSaleFloor", "newBigSaleFloor", "jdDeliveryBanner"]);
  const floats = new Set(["bottomXview", "float", "photoCeiling", "ruleFloat", "topRotate", "tabBarAtmosphere"]);

  function rewrite(text, isSplash, depth) {
    // 缺少编解码能力、数据异常或存在超长整数时，保留原响应。
    const encoded = !/^\s*\{/.test(text);
    if (encoded && (typeof atob !== "function" || typeof btoa !== "function" ||
        !/^[A-Za-z0-9+/]+={0,2}$/.test(text))) return text;
    const json = encoded ? decodeURIComponent(atob(text).split("").map(c =>
      "%" + ("0" + c.charCodeAt(0).toString(16)).slice(-2)).join("")) : text;
    if (/[:,[]\s*-?\d{16,}\s*[,}\]]/.test(json)) return text;
    const obj = JSON.parse(json);
    if (!clean(obj, isSplash, depth)) return text;
    const result = JSON.stringify(obj);
    return encoded ? btoa(encodeURIComponent(result).replace(/%([0-9A-F]{2})/g,
      (_, hex) => String.fromCharCode(parseInt(hex, 16)))) : result;
  }

  function clean(obj, isSplash, depth) {
    if (!obj || typeof obj !== "object" || Array.isArray(obj) || obj.success === false ||
        (obj.code != null && String(obj.code) !== "0")) return false;
    let changed = false;
    if (isSplash && Array.isArray(obj.images) && obj.images.length) {
      obj.images = [];
      if ("showTimesDaily" in obj) obj.showTimesDaily = typeof obj.showTimesDaily === "string" ? "0" : 0;
      changed = true;
    }
    if (!isSplash) {
      for (const [name, field, excluded] of [["floorList", "type", floats], ["floors", "mId", ads]]) {
        if (!Array.isArray(obj[name])) continue;
        const keep = obj[name].filter(item => !excluded.has(item?.[field]));
        if (keep.length < obj[name].length) {
          obj[name] = keep;
          changed = true;
        }
      }
    }
    if (depth < 2) {
      for (const key of ["data", "result"]) {
        const child = obj[key];
        if (typeof child === "string") {
          try {
            obj[key] = rewrite(child, isSplash, depth + 1);
            if (child !== obj[key]) changed = true;
          } catch (_) { /* 普通字符串无需处理 */ }
        } else if (clean(child, isSplash, depth + 1)) changed = true;
      }
    }
    return changed;
  }

  let result = {};
  try {
    const query = /^https:\/\/api\.m\.jd\.com(?::443)?\/client\.action\?([^#]+)$/.exec($request.url)?.[1];
    const ids = query?.split("&").filter(pair => pair.startsWith("functionId="));
    const id = ids?.length === 1 && ids[0].slice("functionId=".length);
    if ((home.has(id) || splash.has(id)) && Number($response.status || $response.statusCode || 200) === 200 &&
        typeof $response.body === "string") {
      const body = rewrite($response.body, splash.has(id), 0);
      if (body !== $response.body) result = { body };
    }
  } catch (_) { /* 非预期响应原样放行 */ }
  $done(result);
})();
