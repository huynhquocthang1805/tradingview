---
description: Kiểm tra cảnh báo giá theo watchlist + lịch sự kiện sắp tới (read-only)
argument-hint: "[mã hoặc để trống = cả watchlist]"
allowed-tools: mcp__tradingview__vn_stock_analysis, mcp__tradingview__vn_market_overview, Read, Bash(python scripts/*), WebSearch
---

# /alerts:canh-bao — Rà cảnh báo giá & lịch sự kiện

Đối tượng: `$ARGUMENTS` (trống = toàn bộ `data/watchlist.json`).

1. **Cảnh báo giá**: với từng mã, đọc mục `alerts` trong `data/watchlist.json`
   (dạng `{"symbol": "FPT", "above": 125000, "below": 110000}`), gọi
   `vn_stock_analysis` lấy giá hiện tại và báo:
   - 🔔 ĐÃ KÍCH HOẠT (giá vượt/thủng mức) — kèm giá, thời điểm phiên
   - ⏳ Còn cách bao nhiêu % tới mức cảnh báo gần nhất
2. **Cảnh báo kỹ thuật tự động** (không cần cấu hình):
   - Giá chạm/thủng dừng lỗ của dự đoán đang mở trong nhật ký → 🚨 khẩn
   - RSI vượt 75 (quá mua) hoặc thủng 30 (quá bán)
   - Giá sát trần/sàn biên độ (< 1%)
3. **Lịch sự kiện 5 phiên tới**: đáo hạn phái sinh (thứ Năm tuần 3), kỳ cơ cấu
   ETF, lịch KQKD của các mã watchlist (WebSearch khi cần, ghi nguồn).
4. Kết thúc: gợi ý cập nhật mức cảnh báo mới nếu mã đã kích hoạt; nhắc đây là
   cảnh báo THÔNG TIN — không phải lệnh; người dùng tự thao tác trên OCB Invest
   (mở bảng giá: https://invest.ocbs.com.vn/mkt-view/market_analyze).
