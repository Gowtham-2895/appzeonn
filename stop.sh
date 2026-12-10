#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "$0")" && pwd)"; for f in "$ROOT"/.pids/*.pid; do [ -f "$f" ] || continue; pid=$(cat "$f"); kill "$pid" 2>/dev/null || true; rm -f "$f"; done; echo "ΖΞΟΝ services stopped"
