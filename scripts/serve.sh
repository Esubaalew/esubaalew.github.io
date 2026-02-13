#!/bin/sh

cd "$(dirname "$0")/.."
port="${1:-8000}"
echo "Serving dist/ at http://localhost:$port"
echo "Press Ctrl+C to stop."
exec .venv/bin/python -m http.server "$port" --directory dist
