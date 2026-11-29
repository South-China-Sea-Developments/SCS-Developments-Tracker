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
