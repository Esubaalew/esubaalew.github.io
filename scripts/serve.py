#!/usr/bin/env python3
"""Serve the built site from dist/ so localhost matches production (SEO pages, kidase, literature, etc.)."""
import functools
import re
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")


_REFRESH_RE = re.compile(
    rb'<meta http-equiv="refresh" content="0;url=([^"]+)"',
    re.I,
)


def _redirect_target(fs_path: str) -> str | None:
    """If the file is a canonical+meta-refresh stub, return the destination path."""
    path = fs_path
    if os.path.isdir(path):
        path = os.path.join(path, "index.html")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as fh:
            head = fh.read(1600)
    except OSError:
        return None
    if b'rel="canonical"' not in head and b"rel='canonical'" not in head:
        return None
    match = _REFRESH_RE.search(head)
    if not match:
        return None
    return match.group(1).decode("utf-8", "replace")


class DistHandler(http.server.SimpleHTTPRequestHandler):
    """Same as the stock handler, but missing paths get dist/404.html."""

    def _send_canonical_redirect(self):
        dest = _redirect_target(self.translate_path(self.path.split("?", 1)[0]))
        if not dest:
            return False
        self.send_response(301)
        self.send_header("Location", dest)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def do_GET(self):
        if self._send_canonical_redirect():
            return
        return super().do_GET()

    def do_HEAD(self):
        if self._send_canonical_redirect():
            return
        return super().do_HEAD()

    def send_error(self, code, message=None, explain=None):
        if code != 404:
            return super().send_error(code, message, explain)
        page = os.path.join(DIST, "404.html")
        try:
            body = open(page, "rb").read()
        except OSError:
            return super().send_error(code, message, explain)
        self.send_response(404, message)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD" and self.wfile:
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    if not os.path.isdir(DIST):
        print(f"Not found: {DIST}")
        print("Build the site first (project venv):")
        print("  python3 -m venv .venv")
        print("  .venv/bin/python -m pip install -r requirements.txt   # Windows: .venv\\Scripts\\python")
        print("  .venv/bin/python build.py")
        sys.exit(1)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    handler = functools.partial(DistHandler, directory=DIST)
    httpd = http.server.HTTPServer(("", port), handler)
    print(f"Serving dist/ at http://127.0.0.1:{port}/")
    print("  (This is the real site — not mkdocs serve.)")
    print("  Safe to re-run build.py while this server is running.")
    print("  SEO / funnel: /work-with-me/  /projects/  /resume/  /contributions/")
    print("  /kidase/   → kidase list")
    print("  /kidase/kedase-hawaryat/  → example liturgy page")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
