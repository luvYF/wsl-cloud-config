#!/usr/bin/env python3
"""Optional login-state collector for GitHub Actions.

Secrets:
  COLLECT_URL   - page to open with authenticated cookies
  COOKIES_JSON  - JSON list of Playwright cookies (name/value/domain/path)
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "collected.json"


def main() -> None:
    url = os.environ["COLLECT_URL"]
    cookies = json.loads(os.environ["COOKIES_JSON"])
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context()
        ctx.add_cookies(cookies)
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3000)
        result = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "url": url,
            "title": page.title(),
            "text": page.locator("body").inner_text()[:20000],
        }
        browser.close()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(f"collected {url} -> {OUT}")


if __name__ == "__main__":
    main()
