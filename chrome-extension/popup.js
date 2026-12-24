// NeoHub for Chrome - the popup: this page (play now / add to Up next) and Up next, scrollable.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (t) => String(t == null ? "" : t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const clock = (s) => { s = Math.round(s || 0); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s % 60).padStart(2, "0"); };
  let page = { url: "", title: "" };

  function chip(state, text) { $("chip").className = "chip " + state; $("chipT").textContent = text; }
  function say(text, bad) { $("msg").textContent = text || ""; $("msg").className = "msg" + (bad ? " bad" : ""); }

  // ---- pairing
  async function showPair(why) {
    $("pairV").hidden = false; $("mainV").hidden = true;
    chip("", "Not paired");
    const { host } = await Neo.get();
    if (host) $("host").value = host;
    $("pairMsg").textContent = why || "";
    $("pairMsg").className = "msg" + (why ? " bad" : "");
  }
  $("pairB").addEventListener("click", async () => {
    let host = $("host").value.trim() || $("host").placeholder;
    const code = $("code").value.replace(/\D/g, "");
    if (!code) { $("pairMsg").textContent = "Type the code from the TV"; $("pairMsg").className = "msg bad"; return; }
    const bare = host.replace(/^https?:\/\//, "").replace(/[:/].*$/, "");
    // Chrome asks you once to let NeoHub talk to NeonMo's address (and nothing else)
    const ok = await chrome.permissions.request({ origins: [`http://${bare}/*`] });
    if (!ok) { $("pairMsg").textContent = "NeoHub needs to reach NeonMo to pair"; $("pairMsg").className = "msg bad"; return; }
    $("pairB").disabled = true; $("pairMsg").textContent = "Pairing…"; $("pairMsg").className = "msg";
    try { await Neo.pair(host, code); start(); }
    catch (e) { $("pairMsg").textContent = /fetch/i.test(e.message) ? `NeonMo isn't answering at ${host}` : e.message; $("pairMsg").className = "msg bad"; }
    $("pairB").disabled = false;
  });
  $("unpairB").addEventListener("click", async () => { await chrome.storage.local.remove("key"); showPair(); });

  // ---- this page
  async function readPage() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = tab && tab.url || "";
    page = { url, title: (tab && tab.title || "").replace(/^\(\d+\)\s*/, "").replace(/ - YouTube$/, "") };
    const web = /^https?:/.test(url);
    $("pageCard").hidden = !web;
    $("pageT").textContent = page.title || url;
    const th = Neo.thumb(url);
    $("pageTh").style.backgroundImage = th ? `url("${th}")` : "";
    $("addB").disabled = $("playB").disabled = !web;
  }
  $("playB").addEventListener("click", async () => {
    say("Sending to the TV…");
    try { const r = await Neo.playNow(page.url, page.title); say(r.ok === false ? (r.message || "The TV said no") : "Playing on the TV", r.ok === false); }
    catch (e) { failed(e); }
  });
  $("addB").addEventListener("click", async () => {
    try {
      const r = await Neo.add(page.url, Neo.ytId(page.url) ? "" : page.title);
      say(r.ok === false ? (r.message || "Couldn't add it") : "Added to Up next", r.ok === false);
      loadQueue();
    } catch (e) { failed(e); }
  });

  // ---- up next, all of it
  async function loadQueue() {
    let d;
    try { d = await Neo.call("/api/queue"); chip("ok", "NeonMo"); }
    catch (e) { return failed(e); }
    const q = d.queue || [];
    paused = !!d.paused;
    $("qH").textContent = (q.length ? `Up next · ${q.length}` : "Up next") + (paused && q.length ? " · paused" : "");
    $("clearB").hidden = $("pauseB").hidden = !q.length;
    $("pauseB").textContent = paused ? "Resume" : "Pause";
    $("pauseB").classList.toggle("on", paused);
    $("qList").innerHTML = q.length ? q.map((it, i) => {
      const th = Neo.thumb(it.url);
      return `<div class="q"><span class="n">${i + 1}</span><span class="th"${th ? ` style="background-image:url('${esc(th)}')"` : ""}></span>
        <span class="ell"><div class="ell t">${esc(it.title || it.url)}</div><div class="ell s">${esc([it.sub, it.dur ? clock(it.dur) : ""].filter(Boolean).join(" · "))}</div></span>
        <button data-play="${i}" title="Play this one now">▶</button><button data-x="${i}" title="Take it out">✕</button></div>`;
    }).join("") : '<div class="empty">Nothing lined up yet.</div>';
    $("qList").querySelectorAll("[data-x]").forEach((b) => b.addEventListener("click", async () => {
      await Neo.call("/api/queue", { op: "remove", index: +b.dataset.x }).catch(failed); loadQueue();
    }));
    $("qList").querySelectorAll("[data-play]").forEach((b) => b.addEventListener("click", async () => {
      const i = +b.dataset.play;
      try {
        if (i > 0) await Neo.call("/api/queue", { op: "move", index: i, to: 0 });
        const r = await Neo.call("/api/queue", { op: "next" });
        say(r.ok === false ? (r.message || "Couldn't play it") : "Playing on the TV", r.ok === false);
      } catch (e) { failed(e); }
      loadQueue();
    }));
  }
  let paused = false;
  // Pause: what's on keeps playing, nothing more starts by itself. Resume: carry on.
  $("pauseB").addEventListener("click", async () => {
    try {
      const r = await Neo.call("/api/queue", { op: paused ? "resume" : "pause" });
      if (r.message === "unknown") say("Pausing needs NeoHub 2026.12.23.3 on NeonMo", true);
      else say(r.paused ? "Up next paused" : "Up next carries on");
    } catch (e) { failed(e); }
    loadQueue();
  });
  $("clearB").addEventListener("click", async () => { await Neo.call("/api/queue", { op: "clear" }).catch(failed); loadQueue(); });

  function failed(e) {
    if (e && e.message === "not paired") return showPair("NeonMo doesn't know this browser any more - pair again");
    chip("bad", "Not answering");
    say("NeonMo isn't answering. Is it on, and on this Wi-Fi?", true);
  }

  async function start() {
    const { host, key } = await Neo.get();
    if (!host || !key) return showPair();
    $("pairV").hidden = true; $("mainV").hidden = false;
    chip("", "NeonMo");
    readPage();
    loadQueue();
  }
  start();
})();
