"""Link-preview images (2026-11-28): the 1200 x 630 pictures social sites and chat apps show when a page of
the tracker is shared. Made once and committed (web/static/og/), not at every build, so the build needs no
browser: one for the site, one per pair of claimants. They hold no numbers, so they do not go stale; run this
again when the claimants or the sub-regions change.

    python web/og/make_cards.py            (needs playwright and chromium)
"""
from __future__ import annotations

import asyncio
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline import schema  # noqa: E402
from web.build import CLAIMANT_ANCHOR, pair_slug  # noqa: E402
from web.geo import VIEW_H, VIEW_W, project, subregion_paths  # noqa: E402

OUT = ROOT / "web" / "static" / "og"
COLOURS = {"CN": "#2a78d6", "VN": "#eb6834", "PH": "#1baf7a", "MY": "#eda100", "ID": "#e87ba4", "TW": "#008300", "BN": "#6250d6"}
FONTS = ROOT / "web" / "static" / "fonts"


def names() -> dict:
    return {r["code"]: r["name"] for r in csv.DictReader(open(ROOT / "data" / "claimants.csv", encoding="utf-8"))}


def card(title: str, kicker: str, line: str, pair: tuple[str, str] | None) -> str:
    paths = subregion_paths(ROOT / "data" / "reference" / "mavd_subregions.geojson")
    # the ten sub-regions in one tint: no shading, so the picture claims no numbers
    shapes = "".join(f'<path d="{d}" fill="{"#cde2fb" if not pair else "#dfe8f0"}" stroke="#ffffff" stroke-width="0.8"/>' for n, d in sorted(paths.items()))
    pts = [project(lon, lat) for lon, lat in CLAIMANT_ANCHOR.values()] + [(0, 0), (VIEW_W, VIEW_H)]
    bx0, bx1 = min(p[0] for p in pts) - 10, max(p[0] for p in pts) + 10
    by0, by1 = min(p[1] for p in pts) - 10, max(p[1] for p in pts) + 10
    dots = ""
    for c, (lon, lat) in CLAIMANT_ANCHOR.items():
        x, y = project(lon, lat)
        on = pair is None or c in pair
        r = 5.5 if on else 3.6
        dots += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{COLOURS[c] if on else "#b8c3cc"}" stroke="#fff" stroke-width="0.8"/>'
    if pair:
        (x1, y1), (x2, y2) = project(*CLAIMANT_ANCHOR[pair[0]]), project(*CLAIMANT_ANCHOR[pair[1]])
        dots = f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#0c1a2a" stroke-width="2.2" stroke-linecap="round" opacity="0.8"/>' + dots
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Outfit; src: url("{(FONTS / 'outfit-latin-wght-normal.woff2').as_uri()}"); font-weight: 100 900; }}
@font-face {{ font-family: Instrument; src: url("{(FONTS / 'instrument-sans-latin-wght-normal.woff2').as_uri()}"); font-weight: 100 900; }}
html, body {{ margin: 0; }}
.card {{ width: 1200px; height: 630px; display: flex; background: #f7f9fb; font-family: Instrument, sans-serif; color: #0c1a2a; overflow: hidden; }}
.text {{ flex: 1; padding: 64px 0 56px 72px; display: flex; flex-direction: column; }}
.kicker {{ font: 700 22px/1.2 Outfit, sans-serif; letter-spacing: 0.12em; text-transform: uppercase; color: #256abf; }}
h1 {{ font: 700 64px/1.05 Outfit, sans-serif; margin: 22px 0 20px; letter-spacing: -0.01em; }}
p {{ font-size: 28px; line-height: 1.35; color: #3c4c59; margin: 0; max-width: 560px; }}
.foot {{ margin-top: auto; font: 600 22px/1.2 Outfit, sans-serif; color: #5d6b76; }}
.map {{ width: 520px; display: flex; align-items: center; justify-content: center; background: #e4edf3; }}
</style></head><body><div class="card"><div class="text"><div class="kicker">{kicker}</div><h1>{title}</h1><p>{line}</p>
<div class="foot">South China Sea Developments Tracker</div></div>
<div class="map"><svg viewBox="{bx0:.1f} {by0:.1f} {bx1 - bx0:.1f} {by1 - by0:.1f}" width="480" height="580" preserveAspectRatio="xMidYMid meet">{shapes}{dots}</svg></div></div></body></html>"""


async def main() -> None:
    from playwright.async_api import async_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    nm = names()
    order = list(schema.DISPLAY_ORDER)
    jobs = [("site.png", card("Assertive moves in the South China Sea", "A continuation of MATS",
                              "Every claimant's steps up in assertiveness, coded the same way, from 1970 to today.", None))]
    prose = {c: ("the " + n if c == "PH" else n) for c, n in nm.items()}
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            title = f"{nm[a]} and {prose[b]}"
            jobs.append((f"pair-{pair_slug(nm, a, b)}.png", card(title[0].upper() + title[1:], "Between claimants",
                         f"Where, how often and how coercively {nm[a]} and {prose[b]} have challenged each other since 1970.", (a, b))))
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={"width": 1200, "height": 630})
        tmp = OUT / "_card.html"   # a file beside the fonts' folder, so the page may load them
        for name, html in jobs:
            tmp.write_text(html, encoding="utf-8")
            await page.goto(tmp.as_uri())
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(100)
            await page.screenshot(path=str(OUT / name), clip={"x": 0, "y": 0, "width": 1200, "height": 630})
        await b.close()
        tmp.unlink()
    try:   # a palette of 128 colours keeps the cards sharp at a fraction of the size
        from PIL import Image
        for name, _ in jobs:
            im = Image.open(OUT / name).convert("RGB")
            im.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(OUT / name, optimize=True)
    except ImportError:
        pass
    print(len(jobs), "cards in", OUT.relative_to(ROOT))


if __name__ == "__main__":
    asyncio.run(main())
