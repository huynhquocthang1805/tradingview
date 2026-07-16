#!/usr/bin/env bash
# statusline.sh — Bảng điều khiển giao dịch trực tiếp trên status line.
# Claude Code truyền JSON phiên qua stdin; script python in đúng 1 dòng.
cd "$(dirname "$0")/.." || exit 0
PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then echo "HTGD | statusline cần Python"; exit 0; fi
exec "$PY" scripts/statusline.py
