(() => {
  "use strict";

  try {
    const request = typeof $request === "undefined" ? null : $request;
    const url = request && request.url;
    if (typeof url !== "string") return;

    // Match the target origin and path while omitting query strings and fragments.
    const match = /^(https?:\/\/(?:[a-z0-9-]+\.)*puh3\.net\.cn(?::[0-9]+)?)(\/[^?#]*)?(?:[?#]|$)/i.exec(url);
    if (!match) return;

    const method = typeof request.method === "string" ? request.method : "UNKNOWN";
    const path = match[2] || "/";
    console.log("[puh3 请求] " + JSON.stringify({ method, url: match[1] + path }));
  } finally {
    $done({});
  }
})();
