---
description: Quét cơ hội — watchlist, xếp hạng setup, cờ hiệu (chỉ dự đoán)
argument-hint: "[breakout|pullback|volume] [hose|hnx|upcom]"
allowed-tools: mcp__tradingview__vn_market_overview, mcp__tradingview__vn_setup_scan, mcp__tradingview__vn_stock_analysis, mcp__tradingview__vn_trade_plan, Bash(python scripts/*), Read
---

# /scan — Quét thị trường theo quy trình chuẩn

Tham số người dùng: `$ARGUMENTS` (mặc định: `breakout hose`).

Thực hiện đúng trình tự, KHÔNG bỏ bước:

1. **Bối cảnh thị trường** — gọi `vn_market_overview` (1D). Tóm tắt 2 dòng:
   xu hướng VNINDEX/VN30 (so với EMA20/EMA50) và breadth. Nếu VNINDEX đang
   "GIẢM" theo prediction → hạ khẩu vị: chỉ báo cáo setup điểm ≥ 75.

2. **Watchlist trước** — đọc `data/watchlist.json`; với ≤ 8 mã đầu, gọi
   `vn_stock_analysis` và liệt kê: giá, %, RSI, hướng dự đoán + tin cậy.
   Đánh dấu mã có tín hiệu thay đổi so với nhật ký dự đoán đang mở.

3. **Quét setup** — gọi `vn_setup_scan` với setup và sàn từ `$ARGUMENTS`.
   Trình bày bảng xếp hạng: mã · điểm · cờ (🚩 ưu tiên / 👀 theo dõi) ·
   tiêu chí đạt. Loại mã vi phạm RISK.md mục 4 (nêu rõ lý do loại).

4. **Cơ hội tốt nhất** — chọn tối đa 2 mã điểm cao nhất đạt chuẩn, gọi
   `vn_trade_plan` cho từng mã (dùng NAV trong RISK.local.md nếu có).
   Trình bày: vùng mua, dừng lỗ, mục tiêu, R:R, khối lượng gợi ý (lô 100),
   và **điều kiện sai kịch bản**.

5. **Chốt phiên quét** — nhắc: "Đây là dự đoán, không phải lệnh. Đối chiếu
   bảng giá OCB Invest trước khi quyết định." Nếu người dùng đồng ý theo dõi
   mã nào, ghi vào nhật ký bằng `python scripts/journal.py add ...`.

Quy tắc trình bày: tiếng Việt, số làm tròn bước giá, không hứa hẹn lợi nhuận.
