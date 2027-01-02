// FPL Lab offline cache: the page and your last data stay available without signal.
const CACHE = "fpl-lab-v75";
const SHELL = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "icon-192.png",
  "icon-512.png",
  "logo-me.png",
  "vendor/fonts/barlow-condensed-700-latin-ext.woff2",
  "vendor/fonts/inter-var-latin.woff2",
  "vendor/fonts/barlow-condensed-700-latin.woff2",
  "styles/tokens.css",
  "styles/base.css",
  "styles/layout.css",
  "styles/components.css",
  "styles/views.css",
  "styles/quiz.css",
  "js/core/state.js",
  "js/core/model.js",
  "js/components/ui.js",
  "js/components/tags.js",
  "js/components/badge.js",
  "js/data/load.js",
  "js/shell/theme.js",
  "js/shell/nav.js",
  "js/components/pitch.js",
  "js/core/plan.js",
  "js/views/scores.js",
  "js/views/live.js",
  "js/views/week.js",
  "js/views/home.js",
  "js/views/afg.js",
  "js/views/planner-decision.js",
  "js/views/planner.js",
  "js/views/planner-views.js",
  "js/views/tpaths.js",
  "js/views/decisions.js",
  "js/views/rivals.js",
  "js/views/rivals-hof.js",
  "js/views/fixtures.js",
  "js/views/team.js",
  "js/views/players.js",
  "js/views/stats.js",
  "js/views/stats-more.js",
  "js/views/xptable.js",
  "js/views/chips.js",
  "js/views/review.js",
  "js/views/vsmodel.js",
  "js/views/model.js",
  "js/views/health.js",
  "js/views/school.js",
  "js/views/quiz.js",
  "js/components/shotmap.js",
  "js/components/styles.js",
  "js/components/player-sheet.js",
  "js/components/team-sheet.js",
  "js/shell/events.js",
  "js/components/explain.js",
  "js/data/github.js",
  "js/components/search.js",
  "js/components/moves-summary.js",
  "js/components/drag.js",
  "js/components/watchlist.js",
  "js/components/reasons.js",
  "js/components/rating.js",
  "js/main.js",
  "plan-solver.js",
  "plan-worker.js"
];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (url.origin === location.origin && url.pathname.includes("/kits/")) {
    // club shirts: show the cached one at once but always re-check, so a redrawn kit comes through
    e.respondWith(caches.open(CACHE).then(c => c.match(e.request).then(hit => {
      const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }).catch(() => hit || Response.error());
      return hit || net;
    })));
  } else if (url.origin === location.origin) {
    // network first, so fresh data and new versions always win; cache as a fallback
    // "no-cache" checks with the server every time, so a new version is never hidden by the browser's 10-minute cache
    // Only a successful response replaces the offline copy. A server error (404, 500, a Pages hiccup mid-deploy)
    // never overwrites it: we answer with the last good copy instead, and pass the error through only when there
    // is no copy at all, so the page's own "data.json returned 500" message still shows.
    const key = url.pathname.endsWith("data.json") ? new Request("data.json") : url.pathname.endsWith("data-extra.json") ? new Request("data-extra.json") : url.pathname.endsWith("awards.json") ? new Request("awards.json") : e.request;
    const cached = () => caches.match(key);
    e.respondWith(fetch(e.request, { cache: "no-cache" }).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(key, copy)); return r; }
      return cached().then(hit => hit || r);
    }).catch(() => cached().then(r => r || caches.match("index.html"))));
  }
});
