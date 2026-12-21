"""Screenshot the running Streamlit copilot (smoke test). Uses the installed Google Chrome via Playwright.

    .venv/bin/streamlit run app/streamlit_app.py --server.headless true --server.port 8599 &
    .venv/bin/python scripts/10_screenshot_app.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8599"

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1500, "height": 1250}, device_scale_factor=1)
    for name, wait_text in [("overview", "Risk personas"), ("lookup", "Draft message to the subscriber")]:
        page.goto(f"{URL}/?page={name}")
        page.get_by_text(wait_text).first.wait_for(timeout=120_000)
        page.wait_for_timeout(4000)                     # let charts finish drawing
        errors = page.locator("[data-testid='stException']").count()
        out = ROOT / "outputs" / "figures" / f"10_app_{name}.png"
        page.screenshot(path=str(out), full_page=True)
        print(f"{name}: screenshot {out.name}, exceptions on page: {errors}")
    browser.close()
