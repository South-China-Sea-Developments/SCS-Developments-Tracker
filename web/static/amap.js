/* The assertiveness map (ticket 27): the ten sub-regions shaded on one ramp by the type-weighted moves of a
   five-year window (declarative 1, demonstrative 2, coercive 3, force 4) or of the build-up since the first
   year, or of a single year (2026-12-18), each with its number of moves and, for a window or a year, an
   arrow when its score rose or fell against the five years (or the year) before. The scale is fixed across every window for the current selection, so a darker
   shade always means more, or harsher, moves. Zoomed in (or a sub-region chosen) the reefs, shoals and
   islands the moves name appear. The scores are computed here from the moves, so the filters (types,
   claimant, directed at) and the weighting switch can recombine them; web.build.window_scores is the
   reference the tests hold this to. Below the map: a timeline, the slider, the filters, decade maps, a
   link to the view (#y2015-c-cn-at-p-t-cf-l-ed-s6-f-scarborough-shoal; -c the build-up, -1 a single year). */
(function () {
  "use strict";
  // the page's data: a shared script file (window.SCS_DATA, lighter pages 2026-11-28), or inline JSON
  function scsData(id) {
    if (window.SCS_DATA && window.SCS_DATA[id] !== undefined) return window.SCS_DATA[id];
    var el = document.getElementById(id);
    return el ? JSON.parse(el.textContent) : null;
  }
  var DATA = scsData("mapdata");
  if (!DATA || typeof maplibregl === "undefined" || !document.getElementById("amap")) return;
  var A = DATA.assert;
  if (!A) return;
  var NAMES = DATA.names, SR_NAMES = DATA.subregion_names, TYPE_LABELS = DATA.type_labels, FEATS = A.features || {};
  var TARGETS = A.targets || {};
  var SPAN = A.span, ENDS = A.ends, FIRST = ENDS[0], LAST = ENDS[ENDS.length - 1], FIRST_YEAR = FIRST - SPAN + 1;
  var TYPES = ["declarative", "demonstrative", "coercive", "force"], TYPE_KEY = { declarative: "d", demonstrative: "m", coercive: "c", force: "f" };
  var ZOOM_FEATURES = 5.8, ZOOM_NAMES = 7;   // features from here in; their names from further in
  var CHANGE = 0.2;                          // an arrow when the score moved by a fifth or more
  var root = getComputedStyle(document.documentElement);
  var RAMP = (root.getPropertyValue("--seq") || "#cde2fb, #9ec5f4, #6da7ec, #3987e5, #256abf, #184f95, #0d366b").split(",").map(function (s) { return s.trim(); });
  var TYPE_COLOUR = {};
  TYPES.forEach(function (t) { TYPE_COLOUR[t] = (root.getPropertyValue("--t-" + t) || "#3987e5").trim(); });
  var INK = (root.getPropertyValue("--ink") || "#0c1a2a").trim();

  function $(id) { return document.getElementById(id); }
  var slider = $("amap-year"), label = $("amap-label"), whenEl = $("amap-when"), whoEl = $("amap-who");
  var claimSel = $("amap-claimant"), targetSel = $("amap-target"), issueSel = $("amap-issue"), sharedBox = $("amap-shared"), detail = $("amap-detail"), playBtn = $("amap-play");
  var canvasBox = $("amap"), decadesBox = $("amap-decades"), timeline = $("amap-timeline");
  var modeInputs = Array.prototype.slice.call(document.querySelectorAll('input[name="amap-mode"]'));
  var typeInputs = Array.prototype.slice.call(document.querySelectorAll('input[name="amap-type"]'));

  // the map opens on the latest five years with moves in them and moves forward as review fills the
  // recent years; the slider still reaches the build year
  var LAST_WITH_MOVES = Math.max.apply(null, A.moves.map(function (m) { return m.y; }).concat([FIRST]));
  var START = Math.min(Math.max(LAST_WITH_MOVES, FIRST), LAST);
  slider.min = String(FIRST);
  slider.max = String(LAST);

  var rampEl = document.querySelector(".amap-ramp");
  if (rampEl) rampEl.style.background = "linear-gradient(to right, " + RAMP.join(", ") + ")";

  var top = document.querySelector(".site-head");
  function sizeStage() { if (top) document.documentElement.style.setProperty("--top-h", top.offsetHeight + "px"); }
  sizeStage();

  var STYLE = scsData("mapstyle") || { version: 8, sources: {}, layers: [] };
  function geoBounds(features) {
    var w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
    function walk(c) {
      if (typeof c[0] === "number") { w = Math.min(w, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]); }
      else c.forEach(walk);
    }
    features.forEach(function (f) { walk(f.geometry.coordinates); });
    return [[w, s], [e, n]];
  }
  var SEA = geoBounds(DATA.subregions.features);
  var phone = window.matchMedia("(max-width: 700px)");
  function padding() {
    var below = phone.matches ? 0 : (top ? top.offsetHeight : 0);
    return { top: phone.matches ? 90 : 24, bottom: 56 + below, left: 24, right: 24 };
  }
  var state = { end: START, who: "ALL", target: "", issue: "", types: TYPES.slice(), sel: null, feat: null, mode: "window", lines: [] };
  // the fronts (wave 1): one issue at a time, its key in the address
  var ISSUES = ["military", "administrative", "energy", "fisheries", "politics"], ISSUE_KEY = { military: "mil", administrative: "adm", energy: "ene", fisheries: "fis", politics: "pol" };
  var LINE_KEY = { eez: "e", dashline: "d", held: "h" }, LINES = ["eez", "dashline", "held"];
  var lineInputs = LINES.map(function (k) { return $("amap-line-" + k); }).filter(Boolean);
  var map = new maplibregl.Map({
    container: "amap", style: STYLE, bounds: SEA, fitBoundsOptions: { padding: padding() },
    minZoom: 3.5, maxZoom: 10, cooperativeGestures: true, attributionControl: false, dragRotate: false, pitchWithRotate: false,
    canvasContextAttributes: { preserveDrawingBuffer: true }   // so the map prints (site.js, scsPrintMap)
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  map.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");
  if (window.scsPrintMap) window.scsPrintMap(map, function () { if (state.sel === null) map.fitBounds(SEA, { padding: 16, animate: false }); });
  window.addEventListener("resize", function () { sizeStage(); map.resize(); if (state.sel === null) { applied = 0; map.fitBounds(SEA, { padding: padding(), animate: false }); } });
  map.on("error", function (e) {
    var msg = e && e.error ? String(e.error.message || e.error) : "";
    if (!/tile|sprite|glyph|font|fetch|network|load|status|json|response/i.test(msg)) console.warn("amap: " + msg);
  });

  // ---- the measure, from the moves -------------------------------------------------------------
  function passes(m) {
    return (state.who === "ALL" || m.c === state.who) && state.types.indexOf(m.t) >= 0 && (!state.target || (m.g || []).indexOf(state.target) >= 0) &&
      (!state.issue || (m.i || []).indexOf(state.issue) >= 0);
  }
  var cache = { key: null };
  function measure() {   // per-year sums for the current filters and weighting, and the scales
    var shared = !!(sharedBox && sharedBox.checked);
    var key = [state.who, state.target, state.issue, state.types.join(","), shared].join("|");
    if (cache.key === key) return cache;
    var years = {};
    A.moves.forEach(function (m) {
      if (!passes(m)) return;
      var w = shared && m.sr.length ? m.w / m.sr.length : m.w;
      var row = years[m.y] || (years[m.y] = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
      m.sr.forEach(function (i) { row[i - 1] += w; });
    });
    function sum(from, to) {
      var s = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
      for (var y = from; y <= to; y++) { var r = years[y]; if (r) for (var i = 0; i < 10; i++) s[i] += r[i]; }
      return s;
    }
    var win = {}, cum = {}, maxW = 0, maxC = 0;
    ENDS.forEach(function (end) {
      win[end] = sum(end - SPAN + 1, end);
      cum[end] = sum(FIRST_YEAR, end);
      maxW = Math.max(maxW, Math.max.apply(null, win[end]));
      maxC = Math.max(maxC, Math.max.apply(null, cum[end]));
    });
    var one = {}, maxY = 0;   // single years (2026-12-18): every year from the first
    for (var yy = FIRST_YEAR; yy <= LAST; yy++) { one[yy] = sum(yy, yy); maxY = Math.max(maxY, Math.max.apply(null, one[yy])); }
    var decades = {}, maxD = 0;
    for (var d = Math.floor(FIRST_YEAR / 10) * 10; d <= LAST; d += 10) {
      decades[d] = sum(d, Math.min(d + 9, LAST));
      maxD = Math.max(maxD, Math.max.apply(null, decades[d]));
    }
    cache = { key: key, win: win, cum: cum, maxW: maxW, maxC: maxC, one: one, maxY: maxY, decades: decades, maxD: maxD };
    return cache;
  }
  // the three modes: "window" (five years to the end), "year" (the end year alone), "cumulative" (since the first)
  function lo() { return state.mode === "year" ? FIRST_YEAR : FIRST; }          // the slider's first end
  function stepOf() { return state.mode === "year" ? 1 : SPAN; }                // what an arrow compares with
  function fromOf(end) { return state.mode === "cumulative" ? FIRST_YEAR : state.mode === "year" ? end : end - SPAN + 1; }
  function spanLabel(end) { return state.mode === "year" ? String(end) : (end - SPAN + 1) + "–" + end; }   // a window or a year
  function windowLabel(end) { return state.mode === "cumulative" ? FIRST_YEAR + "–" + end : spanLabel(end); }
  function scoresAt(end) {
    var M = measure();
    if (end < lo()) return null;
    return (state.mode === "cumulative" ? M.cum : state.mode === "year" ? M.one : M.win)[end];
  }
  function scores() { return scoresAt(state.end); }
  function scaleMax() { var M = measure(); return state.mode === "cumulative" ? M.maxC : state.mode === "year" ? M.maxY : M.maxW; }
  function ends() {   // the ends the slider and the history chart run over
    if (state.mode !== "year") return ENDS;
    var out = []; for (var y = FIRST_YEAR; y <= LAST; y++) out.push(y); return out;
  }
  function fmt(v) { return Math.round(v * 10) / 10; }
  function inWindow() {
    var from = fromOf(state.end);
    return A.moves.filter(function (m) { return m.y >= from && m.y <= state.end && passes(m); });
  }
  function byWeight(a, b) { return b.w - a.w || b.y - a.y || (a.m < b.m ? -1 : 1); }
  function change(n) {   // against the five years (or the year) before: "up", "down" or "", with the earlier score
    if (state.mode === "cumulative") return { dir: "", prev: null };   // a build-up only grows: no arrows
    var now = scores()[n - 1], prevS = scoresAt(state.end - stepOf());
    if (!prevS) return { dir: "", prev: null };
    var prev = prevS[n - 1];
    var dir = now > prev * (1 + CHANGE) && now - prev >= 1 ? "up" : now < prev * (1 - CHANGE) && prev - now >= 1 ? "down" : "";
    return { dir: dir, prev: prev };
  }
  function shaded() {
    var s = scores(), topV = scaleMax();
    return { type: "FeatureCollection", features: DATA.subregions.features.map(function (f) {
      var n = f.properties.n, v = s[n - 1];
      return { type: "Feature", id: n, geometry: f.geometry, properties: { n: n, name: f.properties.name, v: v, f: topV ? Math.sqrt(v / topV) : 0 } };   // square root: the low end stays legible beside the peaks
    }) };
  }
  function colourAt(f) { return RAMP[Math.max(0, Math.min(RAMP.length - 1, Math.round(f * (RAMP.length - 1))))]; }
  function rampExpr() {
    var e = ["interpolate", ["linear"], ["get", "f"]];
    RAMP.forEach(function (c, i) { e.push(i / (RAMP.length - 1), c); });
    return ["case", ["==", ["get", "v"], 0], "rgba(0,0,0,0)", e];
  }

  // ---- markers -----------------------------------------------------------------------------------
  function el(tag, cls, text, parent) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }
  function button(cls, text, title, onClick) {
    var b = el("button", cls, text);
    b.type = "button";
    if (title) { b.title = title; b.setAttribute("aria-label", title); }
    b.addEventListener("click", function (ev) { ev.stopPropagation(); onClick(); });
    return b;
  }
  var markers = [];
  function clearMarkers() { markers.forEach(function (m) { m.remove(); }); markers = []; }
  function drawMarkers(ms) {
    clearMarkers();
    var wl = windowLabel(state.end), prevWl = spanLabel(state.end - stepOf());
    DATA.subregions.features.forEach(function (f) {
      var n = f.properties.n;
      var k = ms.filter(function (m) { return m.sr.indexOf(n) >= 0; }).length, ch = change(n);
      var title = n + " " + f.properties.name + ": " + k + (k === 1 ? " move" : " moves") + " in " + wl +
        (ch.dir ? "; intensity " + ch.dir + " from " + prevWl : "");
      var b = button("amap-count" + (k ? "" : " zero") + (state.sel === n ? " on" : ""), "", title, function () { select(n); });
      el("span", "amap-count-n", String(k), b);
      if (ch.dir) el("span", "amap-arrow " + ch.dir, ch.dir === "up" ? "▲" : "▼", b).setAttribute("aria-hidden", "true");
      markers.push(new maplibregl.Marker({ element: b }).setLngLat(f.properties.lab).addTo(map));
    });
    var atFeature = {};
    ms.forEach(function (m) { (m.f || []).forEach(function (fid) { (atFeature[fid] = atFeature[fid] || []).push(m); }); });
    Object.keys(atFeature).forEach(function (fid) {
      var F = FEATS[fid];
      if (!F) return;
      var list = atFeature[fid], topW = Math.max.apply(null, list.map(function (m) { return m.w; }));
      var wrap = el("span", "amap-feat" + (state.feat === fid ? " on" : ""));
      var size = Math.min(28, 11 + Math.round(5 * Math.sqrt(list.length - 1)));
      var dot = button("amap-feat-dot", list.length > 1 ? String(list.length) : "", F.n + ": " + list.length + (list.length === 1 ? " move" : " moves") + " in " + wl, function () { selectFeature(fid); });
      dot.style.width = dot.style.height = size + "px";
      dot.setAttribute("data-w", String(topW));
      wrap.appendChild(dot);
      el("span", "amap-feat-name", F.n, wrap).setAttribute("aria-hidden", "true");
      markers.push(new maplibregl.Marker({ element: wrap, anchor: "left", offset: [-size / 2, 0] }).setLngLat([F.lon, F.lat]).addTo(map));
    });
  }


  // reefs and small islands (Natural Earth), faint and only when zoomed in: the far view is unchanged
  function addShapes(map, before) {
    var S = DATA.assert && DATA.assert.shapes;
    if (!S) return;
    map.addSource("shp-islands", { type: "geojson", data: S.islands });
    map.addLayer({ id: "shp-islands", type: "fill", source: "shp-islands", minzoom: 5.5,
                   paint: { "fill-color": "#eceee9", "fill-outline-color": "#9aa6ac", "fill-opacity": ["interpolate", ["linear"], ["zoom"], 5.5, 0, 6.2, 1] } }, before);
    map.addSource("shp-reefs", { type: "geojson", data: S.reefs });
    map.addLayer({ id: "shp-reefs", type: "line", source: "shp-reefs", minzoom: 5.5,
                   paint: { "line-color": "#7f97a3", "line-width": 0.9, "line-dasharray": [2, 1.5], "line-opacity": ["interpolate", ["linear"], ["zoom"], 5.5, 0, 6.2, 0.9] } }, before);
    var G = DATA.assert.gazetteer;
    if (!G) return;
    map.addSource("gz", { type: "geojson", data: G });
    map.addLayer({ id: "gz-dot", type: "circle", source: "gz", minzoom: 6,
                   paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 1.4, 9, 3], "circle-color": "#7d8a92",
                            "circle-stroke-color": "#ffffff", "circle-stroke-width": 0.6, "circle-opacity": ["interpolate", ["linear"], ["zoom"], 6, 0, 6.6, 0.85] } }, before);
    map.addLayer({ id: "gz-name", type: "symbol", source: "gz", minzoom: 7.6,
                   layout: { "text-field": ["get", "n"], "text-font": ["Noto Sans Regular"], "text-size": 10, "text-offset": [0, 0.9], "text-anchor": "top", "text-optional": true },
                   paint: { "text-color": "#5d6b76", "text-halo-color": "#ffffff", "text-halo-width": 1.2 } }, before);
  }
  var loaded = false;
  var FILL_BY_ZOOM = ["interpolate", ["linear"], ["zoom"], ZOOM_FEATURES - 0.5, 0.55, ZOOM_FEATURES + 0.5, 0.22];
  function zoomClass() {
    var z = map.getZoom();
    canvasBox.setAttribute("data-zoom", z.toFixed(2));
    canvasBox.classList.toggle("zoomed", z >= ZOOM_FEATURES || state.sel !== null);
    canvasBox.classList.toggle("named", z >= ZOOM_NAMES);
    if (loaded) map.setPaintProperty("asr-fill", "fill-opacity", state.sel !== null ? 0.22 : FILL_BY_ZOOM);
  }
  map.on("zoom", zoomClass);
  map.on("moveend", zoomClass);

  // ---- a gentle zoom in and back out as the page scrolls past the map ----------------------------
  // The scroll adds a small zoom on top of whatever view the reader has: zooming, panning or choosing a
  // sub-region moves the base the scroll works from, so the effect carries on after a manual zoom
  // (the maintainer, 2026-11-22). Off for readers who ask for reduced motion.
  var SCROLL_ZOOM = 0.6;   // the most it zooms in, in zoom levels, halfway down the section
  var still = window.matchMedia("(prefers-reduced-motion: reduce)");
  var scrollBase = null, scrolling = false, applied = 0;
  function rebase() {   // the reader's own view: the current one minus the scroll's share
    scrollBase = { zoom: map.getZoom() - applied, center: map.getCenter() };
  }
  map.on("moveend", function () { if (!scrolling) rebase(); });
  function onScroll() {
    if (!loaded || still.matches) return;
    if (!scrollBase) rebase();
    var section = document.querySelector(".amap");
    var r = section.getBoundingClientRect(), span = Math.max(1, r.height - window.innerHeight);
    var p = Math.min(1, Math.max(0, -r.top / span));
    if (map.isMoving()) return;   // the reader's own zoom or pan, or a fit, is under way: leave it be
    applied = SCROLL_ZOOM * Math.sin(Math.PI * p);
    scrolling = true;
    map.jumpTo({ zoom: Math.min(map.getMaxZoom(), scrollBase.zoom + applied), center: scrollBase.center });
    scrolling = false;
  }
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; onScroll(); });
  }, { passive: true });
  map.on("load", function () {
    loaded = true;
    map.addSource("asr", { type: "geojson", data: shaded() });
    map.addLayer({ id: "asr-fill", type: "fill", source: "asr", paint: { "fill-color": rampExpr(), "fill-opacity": FILL_BY_ZOOM } });
    // hairline white seams between the sub-regions read lighter than dark outlines on the grey sea
    map.addLayer({ id: "asr-line", type: "line", source: "asr", paint: { "line-color": "#ffffff", "line-width": 1.2, "line-opacity": 0.85 } });
    addShapes(map);
    map.addLayer({ id: "asr-sel", type: "line", source: "asr", filter: ["==", ["get", "n"], -1], paint: { "line-color": INK, "line-width": 1.8 } });
    // reference lines, off by default: EEZ boundaries (Marine Regions; dotted grey), China's dashed line (dashed ink)
    if (A.lines) {
      map.addSource("ln-eez", { type: "geojson", data: A.lines.eez });
      map.addLayer({ id: "ln-eez", type: "line", source: "ln-eez", layout: { visibility: "none", "line-cap": "round" },
                     paint: { "line-color": "#6b7780", "line-width": 1.1, "line-dasharray": [0.6, 2.2], "line-opacity": 0.9 } });
      map.addSource("ln-dashline", { type: "geojson", data: A.lines.dashline });
      map.addLayer({ id: "ln-dashline", type: "line", source: "ln-dashline", layout: { visibility: "none" },
                     paint: { "line-color": INK, "line-width": 1.4, "line-opacity": 0.75 } });
    }
    // who holds what (ticket 36), off by default: each held feature a ring in its holder's colour; the
    // Paracels, held whole, a label at the group
    if (A.held && A.held.length) {
      var css = getComputedStyle(document.documentElement), col = ["match", ["get", "h"]];
      Object.keys(NAMES).forEach(function (c) { col.push(c, (css.getPropertyValue("--" + c.toLowerCase()) || "#666").trim() || "#666"); });
      col.push("#666");
      map.addSource("ln-held", { type: "geojson", data: { type: "FeatureCollection", features: A.held.map(function (f) {
        return { type: "Feature", properties: { n: f.n, h: f.h[0], g: f.g, lab: f.n + ": " + f.h.map(function (c) { return NAMES[c] || c; }).join(" and ") + (f.s ? " since " + f.s : "") },
                 geometry: { type: "Point", coordinates: [f.lon, f.lat] } };
      }) } });
      map.addLayer({ id: "ln-held", type: "circle", source: "ln-held", filter: ["==", ["get", "g"], 0], layout: { visibility: "none" },
                     paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, 3, 8, 6], "circle-color": "rgba(0,0,0,0)",
                              "circle-stroke-color": col, "circle-stroke-width": 2 } });
      map.addLayer({ id: "ln-held-label", type: "symbol", source: "ln-held", filter: ["==", ["get", "g"], 1], layout: { visibility: "none",
                     "text-field": ["get", "lab"], "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 3.2] },
                     paint: { "text-color": INK, "text-halo-color": "#ffffff", "text-halo-width": 1.6 } });
      map.on("mousemove", "ln-held", function (ev) { map.getCanvas().title = ev.features[0].properties.lab; });
      map.on("mouseleave", "ln-held", function () { map.getCanvas().title = ""; });
    }
    map.on("mousemove", "asr-fill", function () { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "asr-fill", function () { map.getCanvas().style.cursor = ""; });
    map.on("click", "asr-fill", function (ev) { select(ev.features[0].properties.n); });
    render();
    if (state.sel !== null) fitTo(state.sel, false);
  });

  // ---- selection -------------------------------------------------------------------------------
  function srFeature(n) { return DATA.subregions.features.filter(function (f) { return f.properties.n === n; })[0]; }
  function fitTo(n, animate) {   // clear of the caption, and of the panel where it sits over the map's right side
    var side = phone.matches ? 24 : 420;
    map.fitBounds(geoBounds([srFeature(n)]), { padding: { top: phone.matches ? 90 : 150, bottom: 40, left: 40, right: side }, maxZoom: 7.5, animate: animate !== false });
  }
  function showPanel() {
    var panel = $("amap-explore");
    if (panel && panel.getBoundingClientRect().top > window.innerHeight * 0.75) panel.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function select(n) {
    state.feat = null;
    state.sel = state.sel === n ? null : n;
    render();
    if (state.sel === null) { applied = 0; map.fitBounds(SEA, { padding: padding() }); }
    else { fitTo(n); showPanel(); }
  }
  function selectFeature(fid) {
    var F = FEATS[fid];
    state.feat = fid;
    if (F && F.sr) state.sel = F.sr;
    render();
    showPanel();
  }

  // ---- details ---------------------------------------------------------------------------------
  function moveRow(m, parent) {
    var li = el("li", "amap-move", undefined, parent);
    var head = el("div", "event-row-head", undefined, li);
    el("span", "case-claimant", NAMES[m.c] || m.c, head).setAttribute("data-code", m.c);
    el("span", "event-date", String(m.y), head);
    var a = el("a", "case-id", m.m, head);
    a.href = "cases/" + m.m + ".html";
    el("span", "type-pill", TYPE_LABELS[m.t] || m.t, head).setAttribute("data-type", m.t);
    el("p", "event-summary", m.x.replace(/^\d{4}[^:]{0,24}:\s*/, ""), li);
  }
  function list(ms) {
    var ol = el("ol", "event-list amap-moves", undefined, detail);
    ms.slice(0, 40).forEach(function (m) { moveRow(m, ol); });
    if (ms.length > 40) el("p", "popup-more", "and " + (ms.length - 40) + " more", detail);
  }
  function back(text, fn) { detail.appendChild(button("amap-sr", text, "", fn)); }
  // every place (2026-11-28): the reefs, shoals and islands, each with its page, one click from the map
  function placesLink() { var p = el("p", "amap-places-link", undefined, detail), a = el("a", "", "Every place, by sub-region ›", p); a.href = "features.html"; }
  function summary(ms, extra) {
    var hard = ms.filter(function (m) { return m.w >= 3; }).length;
    el("p", "amap-sum", ms.length + (ms.length === 1 ? " move" : " moves") + (extra || "") + "; " + hard + " coercive or force.", detail);
  }
  function none(what) {
    return state.mode === "cumulative" ? "No " + what + " yet." : state.mode === "year" ? "No " + what + " in " + state.end + "." : "No " + what + " in these five years.";
  }
  // the selected sub-region's score at every window end, on the map's fixed scale (ticket 37); the
  // current window marked, and a click on the chart moves the map to that window
  function drawHistory(n) {
    var NS = "http://www.w3.org/2000/svg", W = 300, H = 74, L = 4, R = 4, T = 8, B = 16;
    var E = ends(), F0 = E[0];
    var max = scaleMax() || 1, xs = function (e) { return L + (W - L - R) * (e - F0) / Math.max(1, LAST - F0); };
    var ys = function (v) { return T + (H - T - B) * (1 - v / max); };
    var vals = E.map(function (e) { return scoresAt(e)[n - 1]; });
    var peak = Math.max.apply(null, vals), at = E[vals.indexOf(peak)];
    var fig = el("figure", "amap-history", undefined, detail);
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Score of sub-region " + n + " for each " + (state.mode === "cumulative" ? "year since " + FIRST_YEAR : state.mode === "year" ? "year" : "five-year window") +
      (state.mode === "year" ? " from " : " ending ") + F0 + " to " + LAST + "; highest " + fmt(peak) + " (" + windowLabel(at) + ")");
    function add(tag, attrs, text) {
      var x = document.createElementNS(NS, tag);
      for (var k in attrs) x.setAttribute(k, attrs[k]);
      if (text !== undefined) x.textContent = text;
      svg.appendChild(x);
      return x;
    }
    add("line", { x1: L, x2: W - R, y1: ys(0), y2: ys(0), "class": "base" });
    // windows past the last coded year are still being coded: drawn faint, not read as a fall
    var CODED = DATA.last_year || LAST;
    function seg(test) {
      var pts = E.map(function (e, i) { return test(e) ? xs(e).toFixed(1) + " " + ys(vals[i]).toFixed(1) : null; }).filter(Boolean);
      return pts.length > 1 ? "M" + pts.join("L") : "";
    }
    add("path", { d: seg(function (e) { return e <= CODED; }), "class": "line" });
    if (CODED < LAST) {
      add("path", { d: seg(function (e) { return e >= CODED; }), "class": "line uncoded" });
      add("text", { x: W - R, y: T + 2, "class": "tick end" }, "being coded");
    }
    add("circle", { cx: xs(state.end), cy: ys(scoresAt(state.end)[n - 1]), r: 4, "class": "now" });
    add("text", { x: L, y: H - 3, "class": "tick" }, String(F0));
    add("text", { x: W - R, y: H - 3, "class": "tick end" }, String(LAST));
    add("rect", { x: 0, y: 0, width: W, height: H, "class": "hit" });
    svg.addEventListener("click", function (ev) {
      var box = svg.getBoundingClientRect(), x = (ev.clientX - box.left) * W / box.width;
      setEnd(Math.round(F0 + (x - L) / (W - L - R) * (LAST - F0)));
    });
    svg.addEventListener("mousemove", function (ev) {
      var box = svg.getBoundingClientRect(), x = (ev.clientX - box.left) * W / box.width;
      var e = Math.max(F0, Math.min(LAST, Math.round(F0 + (x - L) / (W - L - R) * (LAST - F0))));
      svg.querySelector(".hit").textContent = "";
      cap.textContent = windowLabel(e) + ": score " + fmt(scoresAt(e)[n - 1]);
    });
    svg.addEventListener("mouseleave", function () { cap.textContent = capText; });
    fig.appendChild(svg);
    var capText = "Score over time, on the map's scale; highest " + fmt(peak) + " in " + windowLabel(at) + "." +
      (CODED < LAST ? " Years after " + CODED + " are still being coded." : "");
    var cap = el("figcaption", "amap-muted", capText, fig);
  }
  // what moved the score (wave 1): the sub-region's score in these five years and the five before, split by
  // claimant and by type, with the change in each, so an arrow says where it comes from
  function contributions(n, from, to) {
    var shared = !!(sharedBox && sharedBox.checked), out = { c: {}, t: {}, n: 0 };
    A.moves.forEach(function (m) {
      if (m.y < from || m.y > to || !passes(m) || m.sr.indexOf(n) < 0) return;
      var w = shared && m.sr.length ? m.w / m.sr.length : m.w;
      out.c[m.c] = (out.c[m.c] || 0) + w; out.t[m.t] = (out.t[m.t] || 0) + w; out.n += 1;
    });
    return out;
  }
  function signed(v) { var r = fmt(v); return (r > 0 ? "+" : r < 0 ? "−" : "±") + Math.abs(r); }
  function drawChange(n, ch) {
    var before = state.end - stepOf();
    var now = contributions(n, fromOf(state.end), state.end), was = contributions(n, fromOf(before), before);
    var box = el("details", "amap-change", undefined, detail);
    box.open = !!ch.dir;
    el("summary", "", ch.dir ? "What moved the score" : state.mode === "year" ? "Compared with the year before" : "Compared with the five years before", box);
    function rows(key, label, order) {
      var keys = order.filter(function (k) { return now[key][k] || was[key][k]; });
      keys.sort(function (a, b) { return Math.abs((now[key][b] || 0) - (was[key][b] || 0)) - Math.abs((now[key][a] || 0) - (was[key][a] || 0)); });
      return keys.map(function (k) { return [label(k), now[key][k] || 0, was[key][k] || 0]; });
    }
    var byC = rows("c", function (c) { return NAMES[c] || c; }, Object.keys(NAMES)), byT = rows("t", function (t) { return TYPE_LABELS[t] || t; }, TYPES);
    var lead = [];
    if (byC.length && Math.abs(byC[0][1] - byC[0][2]) >= 0.5) lead.push(byC[0][0] + " (" + signed(byC[0][1] - byC[0][2]) + ")");
    if (byT.length && Math.abs(byT[0][1] - byT[0][2]) >= 0.5) lead.push((byT[0][0]).toLowerCase() + " moves (" + signed(byT[0][1] - byT[0][2]) + ")");
    el("p", "amap-muted", "Score " + fmt(ch.prev) + " in " + spanLabel(before) + " (" + was.n + (was.n === 1 ? " move" : " moves") + "), " +
      fmt(scores()[n - 1]) + " in " + spanLabel(state.end) + " (" + now.n + ")." + (lead.length ? " The largest changes: " + lead.join("; by type, ") + "." : ""), box);
    var tbl = el("table", "amap-change-table", undefined, box);
    var head = el("tr", "", undefined, el("thead", "", undefined, tbl));
    ["", spanLabel(before), spanLabel(state.end), "Change"].forEach(function (h, i) { var th = el("th", i ? "num" : "", h, head); th.scope = "col"; });
    var body = el("tbody", "", undefined, tbl);
    [["By claimant", byC], ["By type", byT]].forEach(function (g) {
      if (!g[1].length) return;
      var th = el("th", "grp", g[0], el("tr", "", undefined, body)); th.colSpan = 4; th.scope = "colgroup";
      g[1].forEach(function (r) {
        var tr = el("tr", "", undefined, body), rh = el("th", "", r[0], tr); rh.scope = "row";
        el("td", "num", String(fmt(r[2])), tr); el("td", "num", String(fmt(r[1])), tr); el("td", "num", signed(r[1] - r[2]), tr);
      });
    });
  }
  function renderDetail(all) {
    detail.textContent = "";
    var wl = windowLabel(state.end), s = scores();
    if (state.feat) {
      var F = FEATS[state.feat];
      var fm = all.filter(function (m) { return (m.f || []).indexOf(state.feat) >= 0; }).sort(byWeight);
      el("h2", "amap-detail-head", F.n + ", " + wl, detail);
      if (F.sr) el("p", "amap-where", "In sub-region " + F.sr + " " + SR_NAMES[F.sr] +
        (F.h ? "; held by " + F.h.map(function (c) { return NAMES[c] || c; }).join(" and ") : ""), detail);
      if (F.p) { var fl = el("p", "amap-feature-link", undefined, detail), a = el("a", "", "All moves at " + F.n + " since " + FIRST, fl); a.href = "features/" + F.p + ".html"; }
      if (!fm.length) el("p", "amap-empty", none("moves naming it"), detail);
      else { summary(fm); list(fm); }
      back(state.sel ? "Back to " + state.sel + " " + SR_NAMES[state.sel] : "Back to the whole sea", function () { state.feat = null; render(); });
      placesLink();
      return;
    }
    if (state.sel !== null) {
      var n = state.sel, ch = change(n);
      var ms = all.filter(function (m) { return m.sr.indexOf(n) >= 0; }).sort(byWeight);
      el("h2", "amap-detail-head", n + " " + SR_NAMES[n] + ", " + wl, detail);
      if (!ms.length) el("p", "amap-empty", none("moves in this sub-region"), detail);
      else {
        summary(ms, ", score " + fmt(s[n - 1]));
        drawHistory(n);
        if (ch.prev !== null) el("p", "amap-where", (ch.dir ? "Intensity " + ch.dir + " from " : "About as intense as in ") + spanLabel(state.end - stepOf()) + " (score " + fmt(ch.prev) + ").", detail);
        if (ch.prev !== null) drawChange(n, ch);
        var named = ms.filter(function (m) { return (m.f || []).length; }).length;
        el("p", "amap-hint", named ? named + " of them name a reef, shoal or island, shown on the map." : "None of them names a reef, shoal or island.", detail);
        list(ms);
      }
      back("Back to the whole sea", function () { select(n); });
      placesLink();
      return;
    }
    el("h2", "amap-detail-head", "Across the sea, " + wl, detail);
    if (!all.length) { el("p", "amap-empty", none("moves"), detail); return; }
    summary(all);
    el("p", "amap-hint", state.mode === "cumulative"
      ? "Numbers: moves since " + FIRST_YEAR + ", building up year by year."
      : state.mode === "year"
        ? "Numbers: moves in " + state.end + ". ▲ ▼ a rise or fall of a fifth or more on the year before."
        : "Numbers: moves in these five years. ▲ ▼ a rise or fall of a fifth or more on the five years before.", detail);
    placesLink();
  }

  // ---- the timeline: moves per year by type, the years shown highlighted ------------------------
  var SVG_NS = "http://www.w3.org/2000/svg";
  function svgEl(tag, attrs, parent) {
    var n = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (parent) parent.appendChild(n);
    return n;
  }
  function renderTimeline() {
    if (!timeline) return;
    var counts = {}, peak = 0;
    A.moves.forEach(function (m) {
      if (!passes(m) || (state.sel !== null && m.sr.indexOf(state.sel) < 0)) return;
      var c = counts[m.y] || (counts[m.y] = { declarative: 0, demonstrative: 0, coercive: 0, force: 0 });
      c[m.t] += 1;
    });
    Object.keys(counts).forEach(function (y) { var c = counts[y]; peak = Math.max(peak, c.declarative + c.demonstrative + c.coercive + c.force); });
    var n = LAST - FIRST_YEAR + 1, W = n * 6, H = 40;
    timeline.textContent = "";
    var svg = svgEl("svg", { viewBox: "0 0 " + W + " " + (H + 12), preserveAspectRatio: "none", role: "img",
      "aria-label": "Moves per year, " + FIRST_YEAR + " to " + LAST + (state.sel !== null ? ", sub-region " + state.sel : "") + "; the years on the map are highlighted" }, timeline);
    var from = fromOf(state.end);
    svgEl("rect", { x: (from - FIRST_YEAR) * 6, y: 0, width: (state.end - from + 1) * 6, height: H, class: "amap-tl-band" }, svg);
    for (var y = FIRST_YEAR; y <= LAST; y++) {
      var c = counts[y], x = (y - FIRST_YEAR) * 6, base = H;
      var inside = y >= from && y <= state.end;
      if (c && peak) TYPES.forEach(function (t) {
        if (!c[t]) return;
        var h = c[t] / peak * (H - 2);
        base -= h;
        svgEl("rect", { x: x + 0.5, y: base, width: 5, height: h, fill: TYPE_COLOUR[t], "fill-opacity": inside ? 1 : 0.35 }, svg);
      });
      var hit = svgEl("rect", { x: x, y: 0, width: 6, height: H, fill: "transparent", class: "amap-tl-hit" }, svg);
      var tot = c ? c.declarative + c.demonstrative + c.coercive + c.force : 0;
      svgEl("title", {}, hit).textContent = y + ": " + tot + (tot === 1 ? " move" : " moves") + (c && (c.coercive + c.force) ? ", " + (c.coercive + c.force) + " coercive or force" : "");
      (function (yy) { hit.addEventListener("click", function () { setEnd(state.mode === "window" ? yy + Math.floor(SPAN / 2) : yy); }); })(y);
    }
    [FIRST_YEAR, 1990, 2010, LAST].forEach(function (yy) {
      if (yy < FIRST_YEAR || yy > LAST) return;
      var t = svgEl("text", { x: (yy - FIRST_YEAR) * 6 + 3, y: H + 10, class: "amap-tl-year", "text-anchor": yy === FIRST_YEAR ? "start" : yy === LAST ? "end" : "middle" }, svg);
      t.textContent = String(yy);
    });
  }

  // ---- small maps by decade --------------------------------------------------------------------
  var PROJ = (function () {   // equirectangular, scaled to a 100-wide box
    var b = SEA, k = 100 / (b[1][0] - b[0][0]);
    return { h: (b[1][1] - b[0][1]) * k, x: function (lon) { return (lon - b[0][0]) * k; }, y: function (lat) { return (b[1][1] - lat) * k; } };
  })();
  function pathOf(geom) {
    var polys = geom.type === "Polygon" ? [geom.coordinates] : geom.coordinates, d = "";
    polys.forEach(function (rings) { rings.forEach(function (r) {
      d += r.map(function (c, i) { return (i ? "L" : "M") + PROJ.x(c[0]).toFixed(1) + " " + PROJ.y(c[1]).toFixed(1); }).join("") + "Z";
    }); });
    return d;
  }
  var PATHS = DATA.subregions.features.map(function (f) { return pathOf(f.geometry); });
  function renderDecades() {
    if (!decadesBox) return;
    var M = measure();
    decadesBox.textContent = "";
    Object.keys(M.decades).map(Number).sort().forEach(function (d) {
      var vals = M.decades[d], end = Math.min(d + 9, LAST), current = state.end >= d && state.end <= d + 9;
      var b = button("amap-decade" + (current ? " on" : ""), "", "The " + d + "s: show " + windowLabel(end), function () { setEnd(end); });
      var svg = svgEl("svg", { viewBox: "0 0 100 " + PROJ.h.toFixed(1), "aria-hidden": "true" }, b);
      PATHS.forEach(function (d0, i) {
        var v = vals[i];
        svgEl("path", { d: d0, fill: v && M.maxD ? colourAt(Math.sqrt(v / M.maxD)) : "none", "fill-opacity": "0.75", stroke: "#a7b1b8", "stroke-width": "0.5" }, svg);
      });
      el("span", "amap-decade-label", d + "s", b);
      decadesBox.appendChild(b);
    });
  }

  // ---- one small map per claimant (ticket 38): the window (or build-up) for each claimant alone, with
  // the other filters, on one scale shared by all claimants and all windows, so the maps compare --------
  var claimCache = { key: null };
  function measureByClaimant() {
    var shared = !!(sharedBox && sharedBox.checked);
    var key = [state.target, state.issue, state.types.join(","), shared].join("|");
    if (claimCache.key === key) return claimCache;
    var years = {};
    A.moves.forEach(function (m) {
      if (state.types.indexOf(m.t) < 0 || (state.target && (m.g || []).indexOf(state.target) < 0) || (state.issue && (m.i || []).indexOf(state.issue) < 0)) return;
      var w = shared && m.sr.length ? m.w / m.sr.length : m.w;
      var byY = years[m.c] || (years[m.c] = {}), row = byY[m.y] || (byY[m.y] = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
      m.sr.forEach(function (i) { row[i - 1] += w; });
    });
    var out = { key: key, win: {}, cum: {}, one: {}, maxW: 0, maxC: 0, maxY: 0 };
    Object.keys(NAMES).forEach(function (c) {
      var byY = years[c] || {};
      out.win[c] = {}; out.cum[c] = {}; out.one[c] = {};
      for (var yy = FIRST_YEAR; yy <= LAST; yy++) {
        out.one[c][yy] = byY[yy] ? byY[yy].slice() : [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
        out.maxY = Math.max(out.maxY, Math.max.apply(null, out.one[c][yy]));
      }
      ENDS.forEach(function (end) {
        var w = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0], k = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
        for (var y = FIRST_YEAR; y <= end; y++) {
          var r = byY[y]; if (!r) continue;
          for (var i = 0; i < 10; i++) { k[i] += r[i]; if (y > end - SPAN) w[i] += r[i]; }
        }
        out.win[c][end] = w; out.cum[c][end] = k;
        out.maxW = Math.max(out.maxW, Math.max.apply(null, w));
        out.maxC = Math.max(out.maxC, Math.max.apply(null, k));
      });
    });
    claimCache = out;
    return out;
  }
  var claimantsBox = $("amap-claimants");
  function renderClaimants() {
    if (!claimantsBox) return;
    var M = measureByClaimant(), cum = state.mode === "cumulative", yr = state.mode === "year", max = cum ? M.maxC : yr ? M.maxY : M.maxW;
    claimantsBox.textContent = "";
    Object.keys(NAMES).forEach(function (c) {
      var vals = (cum ? M.cum : yr ? M.one : M.win)[c][state.end] || [], total = vals.reduce(function (a, v) { return a + v; }, 0);
      // the visible name and score lead the button's name; the rest is read out only (accessibility, 2026-11-28)
      var b = button("amap-decade amap-claimant-map" + (state.who === c ? " on" : ""), "", "",
        function () { state.who = state.who === c ? "ALL" : c; claimSel.value = state.who; render(); });
      b.title = NAMES[c] + ", " + windowLabel(state.end) + (total ? ": score " + fmt(total) : ": no moves");
      b.setAttribute("data-code", c);
      var svg = svgEl("svg", { viewBox: "0 0 100 " + PROJ.h.toFixed(1), "aria-hidden": "true" }, b);
      PATHS.forEach(function (d0, i) {
        var v = vals[i];
        svgEl("path", { d: d0, fill: v && max ? colourAt(Math.sqrt(v / max)) : "none", "fill-opacity": "0.75", stroke: "#a7b1b8", "stroke-width": "0.5" }, svg);
      });
      el("span", "amap-decade-label", NAMES[c], b);
      el("span", "amap-claimant-total", fmt(total || 0), b);
      el("span", "sr-only", ", score in " + windowLabel(state.end) + (state.who === c ? "; shown on the map, choose for all claimants" : "; show on the map"), b);
      claimantsBox.appendChild(b);
    });
  }

  // ---- the tick where Chubb's coding ends --------------------------------------------------------
  function clampEnd(y) { return Math.min(LAST, Math.max(lo(), y)); }
  var sourceTick = (function () {
    var ticks = $("amap-ticks"), mats = A.mats_last_year;
    if (!ticks || mats < FIRST_YEAR || mats > LAST) return null;
    return el("span", "amap-tick source", undefined, ticks);
  })();
  function placeTick() {   // on the slider's own range, which starts earlier for single years
    if (!sourceTick) return;
    var mats = A.mats_last_year;
    sourceTick.style.display = mats < lo() ? "none" : "";
    sourceTick.style.left = (100 * (mats - lo()) / Math.max(1, LAST - lo())) + "%";
  }

  // ---- the view in the address: #y2015-c-cn-at-p-t-cf-s6-f-scarborough-shoal ---------------------
  function hashFor() {
    var t = state.types.length === TYPES.length ? "" : "-t-" + state.types.map(function (x) { return TYPE_KEY[x]; }).join("");
    return "#y" + state.end + (state.mode === "cumulative" ? "-c" : state.mode === "year" ? "-1" : "") + (state.who !== "ALL" ? "-" + state.who.toLowerCase() : "") +
      (state.target ? "-at-" + state.target.toLowerCase() : "") + (state.issue ? "-i-" + ISSUE_KEY[state.issue] : "") + t +
      (state.lines.length ? "-l-" + state.lines.map(function (k) { return LINE_KEY[k]; }).join("") : "") +
      (state.sel !== null ? "-s" + state.sel : "") + (state.feat ? "-f-" + (FEATS[state.feat].p || state.feat) : "");
  }
  // a feature in the address is its page's slug (ticket 35): ASCII, where some ids are Chinese
  function featFromSlug(x) {
    if (FEATS[x]) return x;
    for (var k in FEATS) if (FEATS[k].p === x) return k;
    return null;
  }
  function readHash() {
    var m = /^#y(\d{4})(-c|-1)?(?:-([a-z]{2}))?(?:-at-([a-z]))?(?:-i-([a-z]{3}))?(?:-t-([dmcf]+))?(?:-l-([edh]+))?(?:-s(\d{1,2}))?(?:-f-([a-z0-9-]+))?$/.exec(location.hash);
    if (!m) return false;
    var y = parseInt(m[1], 10);
    state.mode = m[2] === "-c" ? "cumulative" : m[2] === "-1" ? "year" : "window";
    if (y >= lo() && y <= LAST) state.end = y;
    else state.end = clampEnd(state.end);
    state.who = m[3] && NAMES[m[3].toUpperCase()] ? m[3].toUpperCase() : "ALL";
    state.target = m[4] && TARGETS[m[4].toUpperCase()] ? m[4].toUpperCase() : "";
    state.issue = ISSUES.filter(function (k) { return ISSUE_KEY[k] === m[5]; })[0] || "";
    state.types = m[6] ? TYPES.filter(function (t) { return m[6].indexOf(TYPE_KEY[t]) >= 0; }) : TYPES.slice();
    if (!state.types.length) state.types = TYPES.slice();
    state.lines = m[7] ? LINES.filter(function (k) { return m[7].indexOf(LINE_KEY[k]) >= 0; }) : [];
    state.sel = m[8] && SR_NAMES[m[8]] ? parseInt(m[8], 10) : null;
    state.feat = m[9] ? featFromSlug(m[9]) : null;
    syncControls();
    return true;
  }
  function syncControls() {
    claimSel.value = state.who;
    if (targetSel) targetSel.value = state.target;
    if (issueSel) issueSel.value = state.issue;
    modeInputs.forEach(function (i) { i.checked = i.value === state.mode; });
    typeInputs.forEach(function (i) { i.checked = state.types.indexOf(i.value) >= 0; });
    lineInputs.forEach(function (i) { i.checked = state.lines.indexOf(i.id.replace("amap-line-", "")) >= 0; });
  }
  function writeHash() {
    if (!history.replaceState) return;
    var isDefault = hashFor() === "#y" + START;
    try { history.replaceState(null, "", isDefault ? location.pathname + location.search : hashFor()); } catch (e) { /* a sandboxed frame */ }
  }
  var linkBtn = $("amap-link"), linkDone = $("amap-link-done");
  if (linkBtn) linkBtn.addEventListener("click", function () {
    var url = location.href.split("#")[0] + hashFor();
    function ok() { linkDone.textContent = "Copied"; setTimeout(function () { linkDone.textContent = ""; }, 2000); }
    try { navigator.clipboard.writeText(url).then(ok, function () { linkDone.textContent = url; }); }
    catch (e) { linkDone.textContent = url; }
  });

  // ---- cite, download or embed this view (ticket 39) -------------------------------------------------
  var citeBox = $("amap-cite-box"), citeEl = $("amap-cite"), embedEl = $("amap-embed"), citeDone = $("amap-cite-done");
  function viewUrl() { return location.href.split("#")[0].split("?")[0] + hashFor(); }
  function viewTitle() {
    var parts = ["Assertive moves, " + windowLabel(state.end), whoLine()];
    if (state.sel !== null) parts.push("sub-region " + state.sel + " " + SR_NAMES[state.sel]);
    if (state.feat) parts.push(FEATS[state.feat].n);
    return parts.join("; ");
  }
  function citation() {
    var d = new Date(), day = d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);
    return "South-China-Sea-Developments project (Angelo M., maintainer) (" + (citeBox.getAttribute("data-year") || d.getFullYear()) +
      "). SCS Developments Tracker, map view: " + viewTitle() + ". Dataset version " + citeBox.getAttribute("data-version") + ". " +
      viewUrl() + " (accessed " + day + "). Data to 2015: Chubb, A. (2022), Maritime Assertiveness Time Series (MATS 1.02).";
  }
  function embedCode() {
    var u = location.href.split("#")[0].split("?")[0] + "?embed=1" + hashFor();
    return '<iframe src="' + u + '" title="' + viewTitle().replace(/"/g, "&quot;") + ' (SCS Developments Tracker)" width="100%" height="560" style="border:0" loading="lazy"></iframe>';
  }
  var credit = $("amap-embed-credit");
  function fillCite() {
    if (credit) credit.href = viewUrl();
    if (citeBox && citeBox.open) { citeEl.value = citation(); embedEl.value = embedCode(); }
  }
  function copy(text, done) {
    function ok() { done.textContent = "Copied"; setTimeout(function () { done.textContent = ""; }, 2000); }
    try { navigator.clipboard.writeText(text).then(ok, function () { done.textContent = "Select the text and copy it"; }); }
    catch (e) { done.textContent = "Select the text and copy it"; }
  }
  if (citeBox) {
    citeBox.addEventListener("toggle", fillCite);
    $("amap-cite-copy").addEventListener("click", function () { fillCite(); copy(citeEl.value, citeDone); });
    $("amap-embed-copy").addEventListener("click", function () { fillCite(); copy(embedEl.value, citeDone); });
    $("amap-png").addEventListener("click", function () { exportImage(); });
  }
  // the map as a PNG: the basemap and shading as drawn, the counts on top, a title and a credit line
  function exportImage() {
    map.once("render", function () {
      var src = map.getCanvas(), r = src.width / src.clientWidth, W = src.width, foot = Math.round(46 * r), head = Math.round(54 * r);
      var out = document.createElement("canvas");
      out.width = W; out.height = src.height + head + foot;
      var g = out.getContext("2d");
      g.fillStyle = "#ffffff"; g.fillRect(0, 0, out.width, out.height);
      g.drawImage(src, 0, head);
      var box = map.getContainer().getBoundingClientRect();
      Array.prototype.forEach.call(map.getContainer().querySelectorAll(".amap-count"), function (b) {
        var bb = b.getBoundingClientRect(), x = (bb.left - box.left + bb.width / 2) * r, y = head + (bb.top - box.top + bb.height / 2) * r;
        var t = (b.querySelector(".amap-count-n") || b).textContent, w = (t.length * 8 + 16) * r, h = 22 * r;
        g.fillStyle = "rgba(255,255,255,0.95)"; g.strokeStyle = "#c9cfd4"; g.lineWidth = r;
        g.beginPath(); if (g.roundRect) g.roundRect(x - w / 2, y - h / 2, w, h, h / 2); else g.rect(x - w / 2, y - h / 2, w, h); g.fill(); g.stroke();
        g.fillStyle = INK; g.font = "600 " + Math.round(13 * r) + "px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText(t, x, y);
      });
      g.textAlign = "left"; g.textBaseline = "alphabetic"; g.fillStyle = INK;
      g.font = "600 " + Math.round(20 * r) + "px sans-serif"; g.fillText("Assertive moves, " + windowLabel(state.end), 16 * r, 30 * r);
      g.font = Math.round(13 * r) + "px sans-serif"; g.fillStyle = "#4a5862"; g.fillText(whoLine() + " · degree of assertiveness, light to dark", 16 * r, 48 * r);
      g.font = Math.round(11 * r) + "px sans-serif"; g.fillStyle = "#4a5862";
      g.fillText("SCS Developments Tracker (South-China-Sea-Developments project), dataset " + citeBox.getAttribute("data-version") + "; data to 2015: Chubb, MATS 1.02.", 16 * r, src.height + head + 18 * r);
      g.fillText("Basemap: OpenFreeMap, OpenMapTiles, © OpenStreetMap contributors. " + viewUrl(), 16 * r, src.height + head + 34 * r);
      out.toBlob(function (blob) {
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "scs-tracker-" + hashFor().slice(1) + ".png";
        document.body.appendChild(a); a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
        if (citeDone) citeDone.textContent = "Image saved";
      }, "image/png");
    });
    map.triggerRepaint();
  }

  // ---- render ----------------------------------------------------------------------------------
  function whoLine() {
    var parts = [state.who === "ALL" ? "All claimants" : NAMES[state.who] || state.who];
    if (state.types.length < TYPES.length) parts.push(state.types.map(function (t) { return (TYPE_LABELS[t] || t).toLowerCase(); }).join(", ") + " only");
    if (state.target) parts.push("directed at " + (TARGETS[state.target] || state.target));
    if (state.issue) parts.push(state.issue + " issues only");
    return parts.join(" · ");
  }
  function render() {
    var wl = windowLabel(state.end);
    slider.min = String(lo());
    placeTick();
    whenEl.textContent = wl;
    label.value = wl;
    slider.value = String(state.end);
    slider.setAttribute("aria-valuetext", wl);
    whoEl.textContent = whoLine();
    var all = inWindow();
    if (loaded) {
      map.getSource("asr").setData(shaded());
      map.setFilter("asr-sel", ["==", ["get", "n"], state.sel === null ? -1 : state.sel]);
      drawMarkers(all);
      zoomClass();
      LINES.forEach(function (k) {
        [k, k + "-label"].forEach(function (id) { if (map.getLayer("ln-" + id)) map.setLayoutProperty("ln-" + id, "visibility", state.lines.indexOf(k) >= 0 ? "visible" : "none"); });
      });
    }
    renderDetail(all);
    renderTimeline();
    renderDecades();
    renderClaimants();
    writeHash();
    fillCite();
  }
  function setEnd(y) { state.end = clampEnd(y); render(); }

  slider.addEventListener("input", function () { setEnd(parseInt(slider.value, 10)); });
  claimSel.addEventListener("change", function () { state.who = claimSel.value; render(); });
  if (targetSel) targetSel.addEventListener("change", function () { state.target = targetSel.value; render(); });
  if (issueSel) issueSel.addEventListener("change", function () { state.issue = issueSel.value; render(); });
  if (sharedBox) sharedBox.addEventListener("change", render);
  lineInputs.forEach(function (i) { i.addEventListener("change", function () {
    state.lines = lineInputs.filter(function (x) { return x.checked; }).map(function (x) { return x.id.replace("amap-line-", ""); });
    render();
  }); });
  modeInputs.forEach(function (i) { i.addEventListener("change", function () { if (i.checked) { state.mode = i.value; state.end = clampEnd(state.end); render(); } }); });
  typeInputs.forEach(function (i) {
    i.addEventListener("change", function () {
      var on = typeInputs.filter(function (x) { return x.checked; }).map(function (x) { return x.value; });
      if (!on.length) { i.checked = true; return; }   // at least one type stays on
      state.types = TYPES.filter(function (t) { return on.indexOf(t) >= 0; });
      render();
    });
  });
  window.addEventListener("hashchange", function () { if (readHash()) { render(); if (state.sel !== null) fitTo(state.sel); } });

  var playTimer = null;
  function stopPlay() { clearInterval(playTimer); playTimer = null; playBtn.setAttribute("aria-pressed", "false"); playBtn.textContent = "Play"; }
  playBtn.addEventListener("click", function () {
    if (playTimer) { stopPlay(); return; }
    if (state.end >= LAST) setEnd(lo());
    playBtn.setAttribute("aria-pressed", "true"); playBtn.textContent = "Pause";
    playTimer = setInterval(function () {
      if (state.end >= LAST) { stopPlay(); return; }
      setEnd(state.end + 1);
    }, 550);
  });

  readHash();
  render();
})();
