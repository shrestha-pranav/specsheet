"""Headless-browser page renderer for sites whose spec tables are client-rendered (r16 owner ruling 2026-12-01; used only after a
data endpoint was looked for and not found). Chromium lives INSIDE the project (.venv-browser, .browsers/), headless, no X display.
Same honest UA as crawl.Net; EVERY request the browser makes (top-level navigation, each redirect hop, each subresource, popups and their
redirects, dedicated/shared workers) is intercepted by CONTEXT-wide routing (ctx.route, installed in __init__ before any page exists, so no page
can be created uncovered) and checked BEFORE it is sent: source-policy crawl mode must be exactly "agent" (unlisted / human_only / none refused)
and robots.txt must allow it; otherwise it is aborted with a logged refusal. Service workers are blocked (their fetches bypass routing) and
WebSockets are denied outright (ctx.route_web_socket without connect_to_server: the page gets a closed socket, no connection to the real server
is ever opened). Third-party trackers/CDNs are therefore blocked unless listed. The top-level page is also paced (>= 1 s, robots Crawl-delay
if larger). Tests: tests/test_a3_browser_r18.py (local servers prove zero forbidden-host hits per path).
Run with .venv-browser/bin/python (playwright is not installed in the system python)."""
import os, sys, time, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))
sys.path.insert(0, str(ROOT))
from crawler import crawl  # noqa: E402

LOCAL_SCHEMES = ("data:", "blob:", "about:")


class Browser:
    def __init__(self, net=None, delay=1.0):
        from playwright.sync_api import sync_playwright
        self.net, self.delay = net or crawl.Net(), delay
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch(headless=True)
        self.ctx = self.b.new_context(user_agent=crawl.UA, locale="en-US", service_workers="block")
        self.blocked, self.websockets = [], []
        self._page = None
        self.final_url = self.refused_hop = None
        # Interception is context-wide and installed BEFORE any page exists: pages opened by the page (popups, window.open, target=_blank) and
        # their redirects inherit it, which a per-page route does not give them.
        self.ctx.route("**/*", self._route)
        self.ctx.route_web_socket("**/*", self._deny_ws)

    def _deny_ws(self, ws):
        """WebSockets are not part of the crawl contract (no robots / policy semantics): denied, never connected to the server."""
        host = urllib.parse.urlsplit(ws.url).netloc.lower()
        self.websockets.append(ws.url)
        self.blocked.append((host, "websocket"))
        print(f"refused: websocket {ws.url}", file=sys.stderr)
        ws.close(code=1008, reason="denied by crawl policy")

    def _is_top(self, request):
        try:
            return bool(self._page) and request.is_navigation_request() and request.frame == self._page.main_frame
        except Exception:
            return False

    def _route(self, r):
        u = r.request.url
        if u.lower().startswith(LOCAL_SCHEMES):
            return r.continue_()
        # Chromium follows redirects inside its network stack WITHOUT re-routing them, so follow them here: every hop is checked
        # BEFORE it is sent (policy + robots), then the final response is fulfilled to the page.
        try:
            top = self._is_top(r.request)
            for _ in range(10):
                why = self.refusal(u)
                if why:
                    self.blocked.append((urllib.parse.urlsplit(u).netloc.lower(), why))
                    if top:
                        self.refused_hop = u
                    return r.abort()
                resp = r.fetch(url=u, max_redirects=0)
                loc = resp.headers.get("location")
                if 300 <= resp.status < 400 and loc:
                    u = urllib.parse.urljoin(u, loc)
                    continue
                if top:
                    self.final_url = u
                return r.fulfill(response=resp)
        except Exception:
            pass
        return r.abort()

    def refusal(self, url):
        """None if the request may be sent, else "policy" | "robots" (logged). Called by the route handler for every request."""
        m = crawl.crawl_mode(url)
        if m != "agent":
            crawl.log_refusal(url, m)
            return "policy"
        if not self.net.allowed(url):
            print(f"refused: robots.txt disallows {url}", file=sys.stderr)
            return "robots"
        return None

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
        page = self._page = self.ctx.new_page()
        self.final_url = self.refused_hop = None
        try:
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            except Exception as e:
                if self.refused_hop:
                    return "refused:redirect", self.refused_hop, ""      # a redirect hop was aborted before it was sent
                raise
            page.wait_for_timeout(wait_ms)
            fin = self.final_url or page.url
            if fin != url and self.refusal(fin):      # belt and braces: the route handler already aborted any such hop
                return "refused:redirect", fin, ""
            html = page.content()
            return resp.status if resp else 0, fin, html
        finally:
            self.net.last[h] = time.time()
            self._page = None
            for pg in list(self.ctx.pages):        # popups the page opened (already routed through the context) do not outlive the render
                try:
                    pg.close()
                except Exception:
                    pass

    def close(self):
        self.b.close(); self.pw.stop()
