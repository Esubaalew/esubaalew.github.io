#!/usr/bin/env python3
"""Serve the built site from dist/ so localhost matches production (SEO pages, kidase, literature, etc.)."""
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

def main():
    if not os.path.isdir(DIST):
        print(f"Not found: {DIST}")
        print("Build the site first (use project venv):")
        print("  python3 -m venv .venv && source .venv/bin/activate  # Windows: .venv\\Scripts\\activate")
        print("  pip install -r requirements.txt")
        print("  python build.py")
        sys.exit(1)
    os.chdir(DIST)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    handler = http.server.SimpleHTTPRequestHandler
    httpd = http.server.HTTPServer(("", port), handler)
    print(f"Serving dist/ at http://127.0.0.1:{port}/")
    print("  (This is the real site — not mkdocs serve.)")
    print("  SEO / funnel: /work-with-me/  /projects/  /resume/  /contributions/")
    print("  /kidase/   → kidase list")
    print("  /kidase/kedase-hawaryat/  → example liturgy page")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()
