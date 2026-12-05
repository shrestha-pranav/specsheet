"""Headless-browser page renderer for sites whose spec tables are client-rendered (r16 owner ruling 2026-12-01; used only after a
data endpoint was looked for and not found). Chromium lives INSIDE the project (.venv-browser, .browsers/), headless, no X display.
Same honest UA as crawl.Net; every page is checked through Net (policy crawl: agent + robots.txt) and paced (>= 1 s, robots Crawl-delay
if larger) BEFORE it is navigated; the final URL after redirects is checked again; third-party hosts (trackers, ads, chat) are aborted.
Run with .venv-browser/bin/python (playwright is not installed in the system python)."""
import os, sys, time, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))
sys.path.insert(0, str(ROOT))
from crawler import crawl  # noqa: E402

FIRST_PARTY_CDN = ("cdn.shopify.com", "shopify.com", "shopifycdn.com")


def _same_site(host, page_host):
    base = ".".join(page_host.split(".")[-2:])
    return host == page_host or host.endswith("." + base) or host in FIRST_PARTY_CDN or host.endswith(".shopifycloud.com")


class Browser:
    def __init__(self, net=None, delay=1.0):
        from playwright.sync_api import sync_playwright
        self.net, self.delay = net or crawl.Net(), delay
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch(headless=True)
        self.ctx = self.b.new_context(user_agent=crawl.UA, locale="en-US")
        self.blocked = []

    def render(self, url, wait_ms=4000, settle_selector=None):
        """-> (status, final_url, html) or (0/'refused:...', url, '')."""
        m = crawl.crawl_mode(url)
        if m != "agent":      # human_only / none / unlisted (default-deny, r17)
            crawl.log_refusal(url, m)
            return "refused:policy", url, ""
        if not self.net.allowed(url):
            return "refused:robots", url, ""
        d = self.net.crawl_delay(url, self.delay)
        h = self.net._host(url)
        wait = self.net.last.get(h, 0) + d - time.time()
        if wait > 0:
            time.sleep(wait)
        page = self.ctx.new_page()
        ph = urllib.parse.urlsplit(url).netloc.lower()

        def route(r):
            rh = urllib.parse.urlsplit(r.request.url).netloc.lower()
            if _same_site(rh, ph):
                return r.continue_()
            self.blocked.append(rh)
            return r.abort()
        page.route("**/*", route)
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(wait_ms)
            fin = page.url
            if fin != url and (crawl.crawl_mode(fin) != "agent" or not self.net.allowed(fin)):
                if crawl.crawl_mode(fin) != "agent":
                    crawl.log_refusal(fin)
                return "refused:redirect", fin, ""
            html = page.content()
            return resp.status if resp else 0, fin, html
        finally:
            self.net.last[h] = time.time()
            page.close()

    def close(self):
        self.b.close(); self.pw.stop()
