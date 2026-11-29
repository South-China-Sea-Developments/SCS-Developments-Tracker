/* The home page's opening curtain (ticket 30); the inner pages' banner strip is CSS only. */
(function () {
  "use strict";
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- home page: the opening curtain, once per reader ----
  var curtain = document.getElementById("curtain");
  if (curtain && !/\bembed\b/.test(document.documentElement.className)) {
    var seen = false;
    try { seen = window.localStorage.getItem("scs-curtain-seen") === "1"; } catch (e) { seen = true; }
    if (!seen && !still) {
      curtain.hidden = false;
      document.documentElement.classList.add("curtain-on");
      // fill the screen: cover it where the logo (left 1 %) and the title (to 74 % of the artwork's width)
      // still fit across; otherwise scale to just fit them across and centre the banner on its blue
      var art = curtain.querySelector("img");
      var place = function () {
        var W = window.innerWidth, H = window.innerHeight, AW = 2219, AH = 950;
        var keepL = 0.008 * AW, keepR = 0.75 * AW;   // the logo's left edge and the title's right end, with a margin
        var s = Math.max(W / AW, H / AH), left;
        if ((keepR - keepL) * s <= W) {
          // cover, shifted so the kept span sits inside, as centred as the crop allows
          var spare = AW * s - W, mid = ((keepL + keepR) / 2) * s - W / 2;
          left = -Math.max(0, Math.min(spare, mid));
          left = Math.min(-0, Math.max(left, W - keepR * s));
          left = Math.min(left, -keepL * s + 0);
          art.style.cssText = "width:" + (AW * s) + "px;height:" + (AH * s) + "px;left:" + left + "px;top:" + ((H - AH * s) / 2) + "px;transform:none";
        } else {
          s = W / (keepR - keepL + 0.02 * AW);
          left = -(keepL - 0.01 * AW) * s;
          art.style.cssText = "width:" + (AW * s) + "px;height:" + (AH * s) + "px;left:" + left + "px;top:" + ((H - AH * s) / 2) + "px;transform:none";
        }
      };
      place();
      window.addEventListener("resize", place);
      var lift = function () {
        if (curtain.classList.contains("up")) return;
        curtain.classList.add("up");
        document.documentElement.classList.remove("curtain-on");
        try { window.localStorage.setItem("scs-curtain-seen", "1"); } catch (e) { /* private mode */ }
        setTimeout(function () { curtain.hidden = true; }, 1000);
      };
      var timer = setTimeout(lift, 1600);
      ["click", "keydown", "wheel", "touchstart"].forEach(function (ev) {
        window.addEventListener(ev, function () { clearTimeout(timer); lift(); }, { once: true, passive: true });
      });
    }
  }

  // ---- printing (2026-11-28): the Print buttons, and the page's address and the day on paper ----
  Array.prototype.forEach.call(document.querySelectorAll("[data-print]"), function (b) {
    b.addEventListener("click", function () { window.print(); });
  });
  var from = document.getElementById("print-from"), fromText = from ? from.textContent : "";
  window.addEventListener("beforeprint", function () {
    if (!from) return;
    var web = /^https?:$/.test(location.protocol) ? " " + location.href : "";
    var d = new Date(), day = d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);   // the reader's own day
    from.textContent = fromText.replace(/\.$/, "") + "; printed " + day + (web ? " from" + web : "") + ".";
  });

  // ---- home page: the latest moves open under the pointer (they also open on click, tap or Enter) ----
  var latest = document.getElementById("amap-latest");
  if (latest && window.matchMedia && window.matchMedia("(hover: hover)").matches) {
    latest.addEventListener("mouseenter", function () { latest.open = true; });
    latest.addEventListener("mouseleave", function () { if (!latest.contains(document.activeElement)) latest.open = false; });
    // the pointer has already opened it: a mouse click keeps it open rather than closing it again
    // (a keyboard Enter, event.detail 0, still toggles it)
    latest.addEventListener("focusout", function (ev) { if (!latest.contains(ev.relatedTarget) && !latest.matches(":hover")) latest.open = false; });
    latest.querySelector("summary").addEventListener("click", function (ev) { if (ev.detail > 0) { ev.preventDefault(); latest.open = true; } });
  }
})();

/* One search box for the whole site (2026-11-28). The button in the menu band (or "/") opens it; the
   index (built with the site: claimants, pairs, places, pages, moves) loads the first time. Every word
   typed must appear, accents and case aside; claimants, pairs and places come before moves. Arrow keys
   move through the results, Enter opens one, Escape closes. The last row searches the moves' list. */
(function () {
  "use strict";
  var box = document.getElementById("site-search"), open = document.getElementById("search-open");
  if (!box || !open) return;
  var q = document.getElementById("search-q"), list = document.getElementById("search-results"), status = document.getElementById("search-status");
  var ROOT = box.getAttribute("data-root") || "", rows = null, loading = false, active = -1, shown = [];
  var KIND = { c: "Claimant", p: "Pair", f: "Place", g: "Page", m: "Move" }, WEIGHT = { c: 60, p: 50, f: 40, g: 30, m: 0 }, CAP = { c: 3, p: 4, f: 4, g: 2, m: 8 };
  function fold(t) { return String(t).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
  function load() {
    if (rows || loading) return;
    loading = true; status.textContent = "Loading the index…";
    var s = document.createElement("script");
    s.src = box.getAttribute("data-index");
    s.onload = function () {
      var raw = (window.SCS_DATA && window.SCS_DATA.search) || [];
      rows = raw.map(function (r) { return { k: r[0], t: r[1], s: r[2], u: r[3], ft: fold(r[1]), hay: fold(r[1] + " " + r[2] + " " + r[4]) }; });
      status.textContent = ""; search();
    };
    s.onerror = function () { loading = false; status.textContent = "The search index could not be loaded."; };
    document.head.appendChild(s);
  }
  function show() {
    box.hidden = false; open.setAttribute("aria-expanded", "true"); load(); q.focus(); q.select();
  }
  function hide(back) {
    if (box.hidden) return;
    box.hidden = true; open.setAttribute("aria-expanded", "false"); setActive(-1);
    if (back) open.focus();
  }
  function setActive(i) {
    active = i;
    Array.prototype.forEach.call(list.children, function (li, j) { li.setAttribute("aria-selected", j === i ? "true" : "false"); });
    if (i >= 0 && list.children[i]) { q.setAttribute("aria-activedescendant", list.children[i].id); list.children[i].scrollIntoView({ block: "nearest" }); }
    else q.removeAttribute("aria-activedescendant");
  }
  function search() {
    var text = q.value.trim(), words = fold(text).split(/\s+/).filter(Boolean);
    list.textContent = ""; shown = []; active = -1;
    if (!words.length || !rows) { q.setAttribute("aria-expanded", "false"); if (rows) status.textContent = ""; return; }
    var hits = [], taken = {};
    rows.forEach(function (r, i) {
      for (var w = 0; w < words.length; w++) if (r.hay.indexOf(words[w]) < 0) return;
      var score = WEIGHT[r.k];
      if (r.ft.indexOf(words[0]) === 0) score += 30;
      else if (new RegExp("(^|[^a-z0-9])" + words[0].replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).test(r.ft)) score += 20;
      if (words.every(function (w) { return r.ft.indexOf(w) >= 0; })) score += 15;
      hits.push({ r: r, score: score, i: i });
    });
    hits.sort(function (a, b) { return b.score - a.score || a.i - b.i; });
    hits.forEach(function (h) { taken[h.r.k] = (taken[h.r.k] || 0) + 1; if (taken[h.r.k] <= CAP[h.r.k]) shown.push(h.r); });
    var moves = hits.filter(function (h) { return h.r.k === "m"; }).length;
    shown.push({ k: "all", t: "Search the moves’ descriptions for “" + text + "”", s: moves ? moves + " move" + (moves === 1 ? "" : "s") + " match" + (moves === 1 ? "es" : "") : "on the Cases page", u: "cases.html?q=" + encodeURIComponent(text) });
    shown.forEach(function (r, j) {
      // an option holds no link (a listbox's options are not themselves interactive); it opens on click or Enter
      var li = document.createElement("li"), a = document.createElement("span");
      li.id = "search-r" + j; li.setAttribute("role", "option"); li.setAttribute("aria-selected", "false");
      li.setAttribute("data-href", ROOT + r.u); a.className = "search-row";
      var kind = document.createElement("span"); kind.className = "search-kind"; kind.textContent = r.k === "all" ? "All" : KIND[r.k];
      var t = document.createElement("span"); t.className = "search-title"; t.textContent = r.t;
      var s = document.createElement("span"); s.className = "search-line"; s.textContent = r.s;
      a.appendChild(kind); a.appendChild(t); a.appendChild(s); li.appendChild(a); list.appendChild(li);
      li.addEventListener("mousemove", function () { if (active !== j) setActive(j); });
      li.addEventListener("click", function (e) { go(j, e.ctrlKey || e.metaKey || e.button === 1); });
      li.addEventListener("auxclick", function (e) { if (e.button === 1) go(j, true); });
    });
    q.setAttribute("aria-expanded", "true");
    var n = hits.length;
    status.textContent = n ? n + " result" + (n === 1 ? "" : "s") + (n > shown.length - 1 ? ", the best " + (shown.length - 1) + " shown" : "") : "Nothing matches every word; try fewer.";
  }
  function go(j, newTab) {
    var href = list.children[j] && list.children[j].getAttribute("data-href"); if (!href) return;
    if (newTab) window.open(href, "_blank", "noopener"); else window.location.href = href;
  }
  open.addEventListener("click", function () { if (box.hidden) show(); else hide(true); });
  q.addEventListener("input", search);
  q.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown" && shown.length) { e.preventDefault(); setActive((active + 1) % shown.length); }
    else if (e.key === "ArrowUp" && shown.length) { e.preventDefault(); setActive(active <= 0 ? shown.length - 1 : active - 1); }
    else if (e.key === "Enter") {
      e.preventDefault();
      var pick = active >= 0 ? active : (shown.length ? 0 : -1);
      if (pick >= 0) go(pick, e.ctrlKey || e.metaKey);
    }
    else if (e.key === "Escape") { e.preventDefault(); if (q.value) { q.value = ""; search(); } else hide(true); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    e.preventDefault(); show();
  });
  document.addEventListener("click", function (e) { if (!box.hidden && !box.contains(e.target) && !open.contains(e.target)) hide(false); });
  box.addEventListener("focusout", function (e) { if (e.relatedTarget && !box.contains(e.relatedTarget) && e.relatedTarget !== open) hide(false); });
})();

/* A map on paper (2026-11-28): before printing, the page is laid out at the paper's width (html.printing,
   the same sizes as the print styles) and the map is redrawn there at once, framed by refit, so what
   prints is the whole picture rather than a stretched or cropped screen; afterwards it goes back. The
   maps are made with preserveDrawingBuffer so the printed canvas keeps its picture. */
window.scsPrintMap = function (map, refit) {
  if (!map) return;
  var html = document.documentElement, camera = null;
  function before() {
    if (camera) return;
    camera = { center: map.getCenter(), zoom: map.getZoom() };
    html.classList.add("printing");
    map.resize();
    if (refit) refit();
    if (map.redraw) map.redraw();
  }
  function after() {
    if (!camera) return;
    html.classList.remove("printing");
    map.resize();
    map.jumpTo(camera);
    camera = null;
  }
  window.addEventListener("beforeprint", before);
  window.addEventListener("afterprint", after);
};
