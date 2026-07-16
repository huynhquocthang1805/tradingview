#!/usr/bin/env bash
# PostTrade.sh — Ghi log sau khi tạo KẾ HOẠCH/DỰ ĐOÁN (PostToolUse hook,
# matcher: mcp__tradingview__vn_trade_plan). Nhận payload JSON qua stdin,
# nối vào nhật ký dự đoán data/journal/YYYY-MM.jsonl.
# LƯU Ý: hệ thống không đặt lệnh — "trade" ở đây là bản ghi dự đoán.
set -u
cd "$(dirname "$0")/../.." || exit 0

PY="$(command -v python3 || command -v python || true)"
[ -z "$PY" ] && exit 0

"$PY" scripts/journal.py hook 2>/dev/null
exit 0
