// NeoHub for Chrome: the right-click menu on links, pages and videos.
importScripts("neo.js");

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: "neo-add", title: "NeoHub: add to Up next", contexts: ["link", "page", "video"] });
    chrome.contextMenus.create({ id: "neo-play", title: "NeoHub: play on the TV now", contexts: ["link", "page", "video"] });
  });
});

function badge(text, color) {
  chrome.action.setBadgeBackgroundColor({ color });
  chrome.action.setBadgeText({ text });
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 3500);
}

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const url = info.linkUrl || info.pageUrl;                       // a link, or the page (a YouTube video page)
  const title = info.linkUrl ? "" : (tab && tab.title || "").replace(/ - YouTube$/, "");
  try {
    const r = info.menuItemId === "neo-play" ? await Neo.playNow(url, title) : await Neo.add(url, title);
    badge(r && r.ok !== false ? "✓" : "!", r && r.ok !== false ? "#66FF00" : "#FF8A00");
  } catch (e) {
    badge(e.message === "not paired" ? "PAIR" : "!", "#FF8A00");
  }
});
