"""Screenshots of the map in a headless browser, for checking a change and for pull requests.

    uv run --group dev python tools/shoot.py [--out out/shots] [--hash '#…'] [--lang es|en] [--name home]

Serves web/ on a free port, opens it at 1280×800 and at phone size (390×844), waits for the map to draw and writes
<name>.png and phone-<name>.png. Prints the page's console errors, if any.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"
SIZES = {"": (1280, 800), "phone-": (390, 844)}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(Quiet, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/shots")
    ap.add_argument("--hash", default="")
    ap.add_argument("--lang", default="")
    ap.add_argument("--name", default="home")
    ap.add_argument("--wait", type=int, default=2500, help="ms to wait after the map is drawn")
    ap.add_argument("--only", choices=["desktop", "phone"], default=None)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    srv, port = serve()
    query = f"?lang={a.lang}" if a.lang else ""
    url = f"http://127.0.0.1:{port}/{query}{a.hash}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for prefix, (w, h) in SIZES.items():
            if a.only and (a.only == "phone") != bool(prefix):
                continue
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            errors: list[str] = []
            page.on("console", lambda m, errors=errors: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto(url)
            page.wait_for_function("document.getElementById('loading')?.classList.contains('hidden') ?? true", timeout=30000)
            page.wait_for_timeout(a.wait)
            path = out / f"{prefix}{a.name}.png"
            page.screenshot(path=str(path))
            print(f"{path}" + (f"  errors: {errors}" if errors else ""))
            page.close()
        browser.close()
    srv.shutdown()


if __name__ == "__main__":
    main()
