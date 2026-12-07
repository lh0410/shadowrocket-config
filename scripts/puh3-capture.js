(() => {
  "use strict";

  function readBody(value) {
    if (value == null) return { body: null };
    if (typeof value === "string") return { body: value };

    const bytes = ArrayBuffer.isView(value)
      ? new Uint8Array(value.buffer, value.byteOffset, value.byteLength)
      : new Uint8Array(value);
    const hexBytes = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0"));

    try {
      const escaped = hexBytes.length ? "%" + hexBytes.join("%") : "";
      return { body: decodeURIComponent(escaped) };
    } catch {
      return { body: hexBytes.join(""), bodyEncoding: "hex" };
    }
  }

  function logRequest(record) {
    // Keep individual lines short so the VPN log can retain long requests.
    const chunks = JSON.stringify(record).match(/.{1,200}/gsu);
    if (chunks.length === 1) {
      console.log("[puh3 请求] " + chunks[0]);
      return;
    }

    const id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8);
    chunks.forEach((chunk, index) => {
      console.log("[puh3 请求] " + id + " " + (index + 1) + "/" + chunks.length + " " + chunk);
    });
  }

  try {
    const request = typeof $request === "undefined" ? null : $request;
    const url = request && request.url;
    if (typeof url !== "string") return;

    const target = /^https?:\/\/(?:[a-z0-9-]+\.)*puh3\.net\.cn(?::[0-9]+)?(?:[/?#]|$)/i;
    if (!target.test(url)) return;

    const method = typeof request.method === "string" ? request.method : "UNKNOWN";
    logRequest({
      method,
      url,
      headers: request.headers || {},
      ...readBody(request.body),
    });
  } finally {
    $done({});
  }
})();
