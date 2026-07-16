---
name: phan-tich-co-ban
description: Phân tích cơ bản (vi mô doanh nghiệp) cho cổ phiếu Việt Nam — đọc P/E, P/B, ROE, EPS qua vn_fundamentals, KPI theo từng ngành, mùa KQKD, cờ đỏ kế toán. Dùng khi người dùng hỏi về định giá, cơ bản, KQKD, doanh nghiệp đắt hay rẻ, có nên nắm giữ dài hạn.
---

# Kỹ năng: Phân tích cơ bản doanh nghiệp VN

## Công cụ

- `vn_fundamentals(symbol)` — vốn hóa, P/E TTM, EPS, ngành, hiệu suất giá,
  và (khi có) P/B, ROE, D/E, tỷ suất cổ tức, biên lãi.
- Kết hợp market-researcher để lấy KQKD quý mới nhất + kế hoạch năm
  (dữ liệu scanner là TTM, có độ trễ so với tin).

## Khung đọc định giá nhanh

- **P/E**: so với (1) chính nó trong quá khứ, (2) trung bình ngành, (3) VNINDEX
  (~12–15). P/E thấp bất thường → hỏi "vì sao rẻ": lợi nhuận đột biến một lần?
  ngành chu kỳ đang đỉnh lợi nhuận? rủi ro quản trị?
- **P/B + ROE** (bắt buộc với ngân hàng, chứng khoán, bảo hiểm): ROE cao bền
  (>18%) xứng đáng P/B cao; P/B < 1 chỉ hấp dẫn nếu tài sản sạch.
- **EPS TTM và pha loãng**: cảnh giác phát hành thêm/ESOP lớn — EPS tương lai
  giảm dù lợi nhuận đi ngang.
- **Ngành chu kỳ (thép, phân bón, thủy sản, chứng khoán): P/E NGƯỢC** —
  rẻ nhất ở đỉnh chu kỳ, đắt nhất ở đáy. Mua khi P/E cao mà biên lợi nhuận
  bắt đầu hồi, không phải khi P/E thấp nhất.

## KPI trọng yếu theo ngành (hỏi researcher khi cần số mới)

| Ngành | Nhìn gì |
|---|---|
| Ngân hàng | NIM, tăng trưởng tín dụng, NPL & bao phủ nợ xấu (LLR), CASA, CIR |
| Chứng khoán | thanh khoản thị trường, dư nợ margin, tự doanh, thị phần môi giới |
| BĐS | quỹ đất sạch pháp lý, presales/backlog, nợ ròng/VCSH, lịch trả trái phiếu |
| Thép | chênh HRC-nguyên liệu, sản lượng, tồn kho, xuất khẩu & thuế phòng vệ |
| Bán lẻ | SSSG, số cửa hàng, biên gộp, chu kỳ hàng tồn |
| Điện | sản lượng hợp đồng (Qc), giá CGM, thủy văn (El Nino/La Nina) |
| Dầu khí | giá dầu, backlog EPC (PVS), giá thuê giàn (PVD), crack spread (BSR) |
| KCN | diện tích cho thuê mới, giá thuê, quỹ đất sẵn sàng, dòng FDI |
| Sữa/tiêu dùng | biên gộp (giá nguyên liệu), thị phần, sức mua |

## Mùa KQKD (T1/T4/T7/T10) — cách giao dịch

1. Trước mùa ~2-3 tuần: tìm ngành có số vĩ mô dẫn dắt tốt (xuất khẩu, tín dụng,
   giá hàng hóa) → kỳ vọng KQKD vượt.
2. `vn_suggest_stocks` + lọc mã có Perf.3M chưa chạy quá xa (chưa price-in).
3. Tin ra: "tin tốt giá không tăng" = phân phối → thoát; "tin xấu giá không giảm"
   = đã chiết khấu → theo dõi đảo chiều.

## Cờ đỏ (loại ngay khỏi gợi ý, ghi lý do)

- Kiểm toán ngoại trừ/nhấn mạnh; chậm nộp BCTC; vào diện cảnh báo/kiểm soát.
- Phải thu & tồn kho phình nhanh hơn doanh thu nhiều quý liên tiếp.
- Lãnh đạo/cổ đông lớn bán chui, thay kiểm toán bất thường, họ hàng sở hữu chéo.
- Trái phiếu đáo hạn lớn không rõ nguồn trả (đặc biệt BĐS).
- Doanh nghiệp "đổi tên đổi nghề" theo trend (thêm chữ AI/năng lượng...).

## Kết hợp 3 lớp khi gợi ý (chuẩn của hệ thống)

Cơ bản trả lời **mua GÌ** (chất lượng + định giá) · Vĩ mô trả lời **mua KHI NÀO
& ngành nào** · Kỹ thuật + nến trả lời **điểm vào/ra**. Một gợi ý đạt chuẩn
phải có đủ 3, cộng kiểm tra tin tức và thẩm định risk-manager.
