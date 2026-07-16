#!/usr/bin/env bash
# EndOfDay.sh — Lưu trạng thái trước khi đóng cửa thị trường / kết thúc phiên
# làm việc (SessionEnd hook). Chụp nhanh watchlist + thống kê nhật ký vào
# data/state/ để PreMarket hôm sau nạp lại.
set -u
cd "$(dirname "$0")/../.." || exit 0

PY="$(command -v python3 || command -v python || true)"
[ -z "$PY" ] && exit 0

"$PY" scripts/eod.py 2>/dev/null
exit 0
