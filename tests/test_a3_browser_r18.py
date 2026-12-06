"""A3 r18 2026-12-05: crawler/browser.py refuses unlisted / robots-disallowed hosts BEFORE any request (navigation, redirect hop,
subresource). Local test server, no external network. Needs .venv-browser (skips otherwise).

  .venv-browser/bin/python tests/test_a3_browser_r18.py   (system python: skipped)
"""
import socket, sys, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    import playwright  # noqa: F401
    sys.path.insert(0, str(ROOT))
    from crawler import browser as B, crawl
    HAVE = True
except Exception:
    HAVE = False

HITS = []
WS_CONN = []          # raw TCP listener standing in for a websocket server: ANY accepted connection is a forbidden hit
PORT = WSPORT = 0


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        host = self.headers.get("Host", "").split(":")[0]
        HITS.append((host, self.path))
        if self.path == "/redir":
            self.send_response(302); self.send_header("Location", f"http://localhost:{PORT}/landing"); self.end_headers(); return
        if self.path == "/redir-ok":
            self.send_response(302); self.send_header("Location", "/ok"); self.end_headers(); return
        body = b"ok"
        pages = {
            "/popup": f'<html><body>p<script>window.open("http://localhost:{PORT}/popup-direct");window.open("/popup-redir");</script></body></html>',
            "/popup-link": f'<html><body><a id=a target=_blank href="http://localhost:{PORT}/popup-link-hit">x</a><script>document.getElementById("a").click()</script></body></html>',
            "/sw-page": '<html><body>sw<script>navigator.serviceWorker.register("/sw.js").then(()=>fetch("/sw-trigger")).catch(()=>{document.title="sw-blocked"})</script></body></html>',
            "/ws-page": f'<html><body>ws<script>for (const u of ["ws://localhost:{WSPORT}/","ws://127.0.0.1:{WSPORT}/"]) {{ try {{ new WebSocket(u) }} catch(e) {{}} }}</script></body></html>',
            "/worker-page": '<html><body>w<script>new Worker("/w.js")</script></body></html>',
        }
        if self.path in pages:
            body = pages[self.path].encode()
        if self.path == "/popup-redir":
            self.send_response(302); self.send_header("Location", f"http://localhost:{PORT}/popup-redir-hit"); self.end_headers(); return
        if self.path == "/sw.js":
            js = f'self.addEventListener("fetch", e => {{ fetch("http://localhost:{PORT}/sw-hit"); }}); self.addEventListener("install", () => {{ fetch("http://localhost:{PORT}/sw-install-hit"); self.skipWaiting(); }});'
            self.send_response(200); self.send_header("Content-Type", "text/javascript"); self.send_header("Content-Length", str(len(js))); self.end_headers(); self.wfile.write(js.encode()); return
        if self.path == "/w.js":
            js = f'fetch("http://localhost:{PORT}/worker-hit", {{mode:"no-cors"}}); fetch("/worker-own");'
            self.send_response(200); self.send_header("Content-Type", "text/javascript"); self.send_header("Content-Length", str(len(js))); self.end_headers(); self.wfile.write(js.encode()); return
        if self.path == "/page":
            body = f'<html><body>hello<img src="http://localhost:{PORT}/pixel.png"><img src="http://127.0.0.1:{PORT}/own.png"></body></html>'.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html" if self.path != "/own.png" else "image/png")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


class FakeNet:
    last = {}
    def allowed(self, url): return "/robots-no" not in url
    def crawl_delay(self, url, d=0): return 0
    def _host(self, url): return url.split("/")[2]


@unittest.skipUnless(HAVE, "playwright not importable (run with .venv-browser/bin/python)")
class Pre(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global PORT, WSPORT
        cls.wss = socket.socket(); cls.wss.bind(("127.0.0.1", 0)); cls.wss.listen(8); WSPORT = cls.wss.getsockname()[1]
        threading.Thread(target=cls._ws_accept, args=(cls.wss,), daemon=True).start()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H); PORT = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.orig = crawl.crawl_mode
        crawl.crawl_mode = lambda u: "agent" if u.split("/")[2].startswith("127.0.0.1") else "unlisted"
        cls.b = B.Browser(net=FakeNet(), delay=0)

    @staticmethod
    def _ws_accept(srv):
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            WS_CONN.append(1); c.close()

    @classmethod
    def tearDownClass(cls):
        crawl.crawl_mode = cls.orig; cls.b.close(); cls.srv.shutdown(); cls.wss.close()

    def setUp(self):
        HITS.clear(); WS_CONN.clear(); self.b.blocked.clear(); self.b.websockets.clear()

    def forbidden(self):
        return [h for h in HITS if h[0] == "localhost"]

    def test_listed_passes(self):
        st, fin, html = self.b.render(f"http://127.0.0.1:{PORT}/ok", wait_ms=200)
        self.assertEqual(st, 200); self.assertIn("ok", html)

    def test_listed_redirect_followed(self):
        st, fin, html = self.b.render(f"http://127.0.0.1:{PORT}/redir-ok", wait_ms=200)
        self.assertEqual((st, fin.endswith("/ok")), (200, True))

    def test_unlisted_top_level_never_contacted(self):
        st, _, _ = self.b.render(f"http://localhost:{PORT}/x", wait_ms=200)
        self.assertEqual(st, "refused:policy"); self.assertEqual(HITS, [])

    def test_unlisted_redirect_never_contacted(self):
        st, _, html = self.b.render(f"http://127.0.0.1:{PORT}/redir", wait_ms=200)
        self.assertEqual(st, "refused:redirect"); self.assertEqual(html, "")
        self.assertEqual([h for h in HITS if h[0] == "localhost"], [])
        self.assertIn("localhost", [h.split(":")[0] for h, _ in self.b.blocked])

    def test_subresource_to_unlisted_aborted_listed_kept(self):
        st, _, _ = self.b.render(f"http://127.0.0.1:{PORT}/page", wait_ms=500)
        self.assertEqual(st, 200)
        self.assertEqual([h for h in HITS if h[0] == "localhost"], [])
        self.assertIn(("127.0.0.1", "/own.png"), HITS)

    def test_robots_disallowed_never_sent(self):
        st, _, _ = self.b.render(f"http://127.0.0.1:{PORT}/robots-no", wait_ms=200)
        self.assertEqual(st, "refused:robots"); self.assertEqual(HITS, [])

    def test_popup_and_popup_redirect_never_contact_unlisted(self):
        st, _, _ = self.b.render(f"http://127.0.0.1:{PORT}/popup", wait_ms=1200)
        self.assertEqual(st, 200)
        self.assertEqual(self.forbidden(), [])
        self.assertIn(("127.0.0.1", "/popup-redir"), HITS)        # the listed popup target was fetched (and its redirect hop refused)
        self.assertIn("localhost", {h.split(":")[0] for h, _ in self.b.blocked})

    def test_target_blank_link_never_contacts_unlisted(self):
        self.b.render(f"http://127.0.0.1:{PORT}/popup-link", wait_ms=1000)
        self.assertEqual(self.forbidden(), [])

    def test_service_worker_blocked_zero_hits(self):
        st, _, html = self.b.render(f"http://127.0.0.1:{PORT}/sw-page", wait_ms=1500)
        self.assertEqual(st, 200)
        self.assertEqual(self.forbidden(), [])
        self.assertNotIn(("127.0.0.1", "/sw.js"), HITS)           # registration is rejected before the worker script is even fetched
        self.assertIn("sw-blocked", html)

    def test_websocket_denied_never_connected(self):
        self.b.render(f"http://127.0.0.1:{PORT}/ws-page", wait_ms=1200)
        self.assertEqual(WS_CONN, [])                               # neither the unlisted nor the listed host saw a connection
        self.assertEqual(len(self.b.websockets), 2)
        self.assertEqual(self.forbidden(), [])

    def test_worker_requests_checked(self):
        self.b.render(f"http://127.0.0.1:{PORT}/worker-page", wait_ms=1000)
        self.assertEqual(self.forbidden(), [])
        self.assertIn(("127.0.0.1", "/worker-own"), HITS)

    def test_context_interception_installed_before_any_page(self):
        self.assertEqual(self.b.ctx.pages, [])
        self.assertEqual(self.b.ctx.service_workers, [])


if __name__ == "__main__":
    unittest.main()
