---
description: Gợi ý cổ phiếu TÍCH HỢP — vĩ mô + kỹ thuật + mô hình nến + cơ bản + tin tức VN/thế giới (chỉ dự đoán)
argument-hint: "[hose|hnx|upcom] [số lượng]"
allowed-tools: mcp__tradingview__vn_suggest_stocks, mcp__tradingview__vn_market_overview, mcp__tradingview__vn_candle_scan, mcp__tradingview__vn_fundamentals, mcp__tradingview__vn_stock_analysis, mcp__tradingview__vn_trade_plan, mcp__tradingview__coin_analysis, WebSearch, Read, Bash(python scripts/*), Task
---

# /goi-y — Gợi ý cổ phiếu tích hợp đa lớp

Tham số: `$ARGUMENTS` (mặc định: `hose 5`). Đọc kỹ 3 skill: `mo-hinh-nen`,
`vi-mo-viet-nam`, `phan-tich-co-ban` trước khi bắt đầu. Chạy đủ 6 bước:

## Bước 1 — Chế độ thị trường & vĩ mô (skill vi-mo-viet-nam)
- Gọi `vn_market_overview` và `coin_analysis(symbol="DXY", exchange="tvc")`.
- WebSearch nhanh (≤2 lượt): tin SBV/tỷ giá/Fed và sự kiện lớn 7 ngày qua
  ("chứng khoán Việt Nam tuần này", "tỷ giá USD/VND SBV"). Ghi nguồn + ngày.
- Kết luận chế độ: 🟢/🟡/🔴 + 2-3 ngành được vĩ mô ủng hộ (theo chuỗi nhân quả).

## Bước 2 — Gợi ý định lượng
- Gọi `vn_suggest_stocks(exchange, limit)` (dùng NAV từ RISK.local.md nếu có).
- Trình bày bảng: mã · điểm tổng hợp · điểm thành phần (setup/nến/cơ bản) ·
  mô hình nến · ngành. Nếu chế độ 🔴: nói rõ hệ số giảm điểm đã áp dụng.

## Bước 3 — Kiểm tra tin tức từng ứng viên (BẮT BUỘC trước khi kết luận)
- Với tối đa 3 mã điểm cao nhất: giao agent **market-researcher** (Task tool)
  tìm xúc tác & rủi ro tin tức VN + thế giới của từng mã (KQKD, cổ tức,
  dự án, ngành, giá hàng hóa liên quan). Chạy song song nếu được.
- Mã có tin tiêu cực trọng yếu chưa phản ánh → loại hoặc hạ bậc, nêu lý do.

## Bước 4 — Soi nến & cơ bản mã chung cuộc
- `vn_candle_scan(symbol=...)` đọc nến chi tiết + `vn_fundamentals(...)`
  đối chiếu định giá theo khung skill phan-tich-co-ban (P/E ngược với ngành
  chu kỳ; P/B+ROE với ngân hàng/chứng khoán; cờ đỏ → loại).

## Bước 5 — Kế hoạch & thẩm định
- `vn_trade_plan` cho 1-2 mã tốt nhất → giao agent **risk-manager** thẩm định
  (có quyền phủ quyết). Chỉ trình bày kế hoạch đã qua thẩm định.

## Bước 6 — Tổng hợp cuối
Với mỗi gợi ý, trình bày đủ 5 lớp luận điểm:
```
[MÃ] — [ngành] — Điểm …/100 — Tin cậy …%
① Vĩ mô: … ② Cơ bản: P/E …, … ③ Kỹ thuật: setup …
④ Nến: … ⑤ Tin tức: … (nguồn, ngày)
Kế hoạch: vào … | dừng … | mục tiêu … | R:R … | KL … (lô 100)
Sai kịch bản khi: …
```
Kết bằng: nhắc ghi nhật ký (`python scripts/journal.py add ...`) cho mã người
dùng chọn theo dõi, và: "Đây là dự đoán tổng hợp, KHÔNG phải khuyến nghị đầu tư
— bạn tự quyết định và tự đặt lệnh trên OCB Invest."
