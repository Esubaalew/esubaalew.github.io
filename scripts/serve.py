#!/usr/bin/env python3
"""Serve the built site from dist/ so localhost shows all pages (including /kidase, /kidase/<slug>)."""
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

def main():
    if not os.path.isdir(DIST):
        print(f"Not found: {DIST}")
        print("Run: python build.py")
        sys.exit(1)
    os.chdir(DIST)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    handler = http.server.SimpleHTTPRequestHandler
    httpd = http.server.HTTPServer(("", port), handler)
    print(f"Serving dist/ at http://127.0.0.1:{port}/")
    print("  /kidase         → kidase list")
    print("  /kidase/kedase-hawaryat  → liturgy page")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()
