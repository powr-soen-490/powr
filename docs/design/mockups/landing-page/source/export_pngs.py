# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

"""
Export the landing-page mockups (.dc.html artboards) to the PNGs in the folder above.

The artboards come from the Claude Design canvas "powr landing page". This script turns
each one into plain HTML (loops expanded, the dashboard inlined, logos and fonts made
local) and screenshots it with Playwright.

    npm install --prefix /tmp/powr-fonts @fontsource-variable/geist @fontsource-variable/inter
    pip install playwright && playwright install chromium
    python docs/design/mockups/landing-page/source/export_pngs.py /tmp/powr-fonts/node_modules
"""

import os
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

SOURCE = Path(__file__).resolve().parent
OUTPUT = SOURCE.parent
FONTS = Path(sys.argv[1]) / "@fontsource-variable"

# Canvas upload ids of the logos, mapped to the copies kept next to this script.
LOGOS = {
    "ec7f049547f3ab6f07fa28e890732640": SOURCE / "powr-logo.svg",
    "86b828f33dda59facedecffbc595d1b8": SOURCE / "powr-logo-reversed.svg",
}
FONT_CSS = "".join(
    f"@font-face{{font-family:'{family}';font-weight:100 900;"
    f"src:url('{(FONTS / folder / 'files' / file).as_uri()}') format('woff2')}}"
    for family, folder, file in (
        ("Geist", "geist", "geist-latin-wght-normal.woff2"),
        ("Inter", "inter", "inter-latin-wght-normal.woff2"),
    )
)

# (artboard, viewport width, viewport height, full page, scale, output file)
SHOTS = [
    ("Main", 1440, 900, True, 1, "01-landing-page-desktop.png"),
    ("Main", 390, 844, True, 1, "02-landing-page-mobile.png"),
    ("Dashboard", 1176, 640, False, 2, "03-hero-dashboard.png"),
    ("NavSignedIn", 1440, 300, False, 2, "04-top-bar-signed-in.png"),
]


def px(value: float, scale: float) -> str:
    return f"{round(value * scale)}px"


def dish_forecast() -> list[dict[str, str]]:
    """Same numbers as renderVals() in Main.dc.html: (day, P50, P10, P90) portions."""
    days = [
        ("M", 22, 18, 27), ("T", 18, 14, 23), ("W", 20, 16, 25), ("T", 24, 19, 30),
        ("F", 31, 25, 38), ("S", 44, 36, 53), ("S", 38, 31, 46), ("M", 21, 17, 26),
        ("T", 19, 15, 24), ("W", 23, 18, 28), ("T", 26, 21, 32), ("F", 34, 28, 42),
        ("S", 52, 43, 62), ("S", 41, 34, 50),
    ]
    scale = 128 / 62
    return [
        {
            "d": day, "h": px(p50, scale), "lo": px(p10, scale), "rng": px(p90 - p10, scale),
            "fill": "#004737" if i % 7 in (5, 6) else "#7FA39B",
        }
        for i, (day, p50, p10, p90) in enumerate(days)
    ]


def feta_forecast() -> list[dict[str, str]]:
    """Same numbers as renderVals() in Dashboard.dc.html: kg of feta per day."""
    kg = [3.1, 2.6, 2.9, 3.4, 4.4, 6.2, 5.3, 3.0, 2.7, 3.2, 3.7, 4.8, 7.4, 5.8]
    scale = 150 / (7.4 * 1.22)
    bars = []
    for i, value in enumerate(kg):
        weekend = i % 7 in (5, 6)
        low, high = value * 0.82, value * 1.22
        bars.append({
            "d": str(7 + i), "v": f"{value:.1f}", "h": px(value, scale),
            "lo": px(low, scale), "rng": px(high - low, scale),
            "fill": "#004737" if weekend else "#7FA39B",
            "labelColor": "#004737" if weekend else "#5C5C5C",
        })
    return bars


DATA = {"Main": {"fc": dish_forecast()}, "Dashboard": {"bars": feta_forecast()}, "NavSignedIn": {}}


def artboard(name: str) -> tuple[str, str]:
    """Return the artboard's <helmet> styles and its markup, with loops and logos resolved."""
    text = (SOURCE / f"{name}.dc.html").read_text()
    helmet = re.search(r"<helmet>(.*?)</helmet>", text, re.S).group(1)
    helmet = re.sub(r"<link[^>]*fonts\.(?:googleapis|gstatic)[^>]*>", "", helmet)
    body = re.search(r"</helmet>(.*)</x-dc>", text, re.S).group(1)
    data = DATA[name]

    def expand(loop: re.Match[str]) -> str:
        items, alias, template = data[loop.group(1)], loop.group(2), loop.group(3)
        hole = re.compile(r"\{\{\s*" + alias + r"\.(\w+)\s*\}\}")
        return "".join(hole.sub(lambda m, item=item: str(item[m.group(1)]), template) for item in items)

    body = re.sub(r'<sc-for list="\{\{(\w+)\}\}" as="(\w+)"[^>]*>(.*?)</sc-for>', expand, body, flags=re.S)
    for upload_id, path in LOGOS.items():
        body = body.replace(f"/_blob/{upload_id}", path.as_uri())
    return helmet, body


def write_page(name: str, folder: Path) -> Path:
    helmet, body = artboard(name)
    if "<dc-import" in body:
        _, dashboard = artboard("Dashboard")
        body = re.sub(r'<dc-import name="Dashboard"[^>]*></dc-import>', dashboard, body)
    page = folder / f"{name}.html"
    page.write_text(
        f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<style>{FONT_CSS}</style>{helmet}</head><body>{body}</body></html>"
    )
    return page


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        # CHROME_PATH lets you use an installed Chrome instead of Playwright's Chromium.
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        for name, width, height, full_page, scale, filename in SHOTS:
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=scale)
            page.goto(write_page(name, Path(tmp)).as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            page.screenshot(path=str(OUTPUT / filename), full_page=full_page)
            page.close()
            print(f"wrote {filename}")
        browser.close()


if __name__ == "__main__":
    main()
