// NeoHub for Chrome - talking to NeonMo (neo-remote, port 8780), shared by the popup and the right-click menu.
// The key NeonMo gives at pairing stays in this browser's extension storage; it isn't in any file.
const Neo = (() => {
  "use strict";
  const get = () => chrome.storage.local.get(["host", "key"]);
  async function call(path, body) {
    const { host, key } = await get();
    if (!host || !key) throw new Error("not paired");
    const r = await fetch(`http://${host}${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json", "X-Neo-Phone": key },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (r.status === 401) { await chrome.storage.local.remove("key"); throw new Error("not paired"); }
    return r.json();
  }
  // a YouTube video's own title (YouTube's public oEmbed - no account)
  function ytId(url) {
    try {
      const u = new URL(url);
      const h = u.hostname.replace(/^(www|m|music)\./, "");
      let v = "";
      if (h === "youtu.be") v = u.pathname.split("/")[1] || "";
      else if (h.endsWith("youtube.com")) v = u.searchParams.get("v") || (u.pathname.match(/^\/(shorts|live|embed)\/([^/?#]+)/) || [])[2] || "";
      return /^[A-Za-z0-9_-]{6,20}$/.test(v) ? v : "";
    } catch (e) { return ""; }
  }
  async function titleFor(url) {
    const v = ytId(url);
    if (!v) return { title: "", channel: "" };
    try {
      const r = await fetch("https://www.youtube.com/oembed?format=json&url=" + encodeURIComponent("https://www.youtube.com/watch?v=" + v));
      const d = await r.json();
      return { title: (d.title || "").slice(0, 200), channel: (d.author_name || "").slice(0, 120) };
    } catch (e) { return { title: "", channel: "" }; }
  }
  const thumb = (url) => ytId(url) ? `https://i.ytimg.com/vi/${ytId(url)}/mqdefault.jpg` : "";
  async function add(url, title, channel) {
    if (!title) ({ title, channel } = await titleFor(url));
    return call("/api/queue", { op: "add", url, title: title || "", sub: channel || "", play_if_idle: true });
  }
  async function playNow(url, title) {
    if (!title) ({ title } = await titleFor(url));
    return call("/api/cast", { url, title: title || "" });
  }
  async function pair(host, code) {
    host = host.trim().replace(/^https?:\/\//, "").replace(/\/.*$/, "");
    if (!/:\d+$/.test(host)) host += ":8780";
    const r = await fetch(`http://${host}/api/pair`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, name: "Chrome", look: "neon" }),
    });
    const d = await r.json().catch(() => ({}));
    if (!d.ok || !d.key) throw new Error(d.error || "NeonMo said no");
    await chrome.storage.local.set({ host, key: d.key });
    return host;
  }
  return { get, call, add, playNow, pair, ytId, thumb, titleFor };
})();
