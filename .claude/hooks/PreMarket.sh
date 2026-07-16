#!/usr/bin/env bash
# PreMarket.sh — Nạp bối cảnh thị trường trước phiên (SessionStart hook).
# stdout của hook này được đưa vào ngữ cảnh của Claude khi phiên bắt đầu.
# An toàn khi offline: script python tự hạ cấp, không bao giờ làm hỏng phiên.
set -u
cd "$(dirname "$0")/../.." || exit 0

PY="$(command -v python3 || command -v python || true)"
[ -z "$PY" ] && { echo "[PreMarket] Không tìm thấy Python — bỏ qua nạp bối cảnh."; exit 0; }

echo "═══════════════════════════════════════════════"
echo " BỐI CẢNH TRƯỚC PHIÊN — Hệ thống giao dịch OCBS"
echo "═══════════════════════════════════════════════"
"$PY" scripts/vn_scan.py --premarket 2>/dev/null || echo "[PreMarket] Chưa lấy được dữ liệu trực tuyến — dùng MCP tool vn_market_overview khi cần."
exit 0
