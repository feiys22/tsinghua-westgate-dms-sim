"""Render the static artwork only. The two PNGs are included, so normal builds skip this step."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "arena_model" / "assets" / "animation"


def main(scenarios=("S0", "S4")):
    temp = ROOT / "_tmp_artwork"
    temp.mkdir(exist_ok=True)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(temp)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        page = browser.new_page(viewport={"width": 3304, "height": 900}, device_scale_factor=1)
        for scenario in scenarios:
            # A fragment-only navigation does not re-evaluate the script.
            page.goto("about:blank")
            page.goto((ASSETS / "scene.html").as_uri() + "#" + scenario)
            page.evaluate("document.fonts.ready")
            page.evaluate("""async () => {
                const icons = Array.from(document.querySelectorAll("svg image"))
                if (icons.length !== 6) throw Error("Expected six legend icons")
                await Promise.all(icons.map(node => {
                    const image = new Image()
                    image.src = node.getAttribute("href")
                    return image.decode()
                }))
            }""")
            if page.locator("svg").count() != 2 or scenario not in page.locator("svg").first.text_content():
                raise ValueError(f"Missing artwork for {scenario}")
            page.screenshot(path=ASSETS / f"{scenario}.png")
        browser.close()


if __name__ == "__main__":
    main(("S0","S4","Full","Dynamic"))
