# Quy tắc Forex — CHỈ TẢI CHO QUY TRÌNH LÀM VIỆC FOREX

> Phạm vi: tệp này chỉ áp dụng khi người dùng hỏi về forex/vàng/tỷ giá
> (EURUSD, XAUUSD, DXY, USDVND…). KHÔNG áp dụng cho cổ phiếu VN.

## Bối cảnh pháp lý (quan trọng)

- Cá nhân tại Việt Nam không được cấp phép giao dịch forex margin qua các
  sàn quốc tế; các "sàn forex" mời chào trong nước hoạt động ngoài khung pháp
  lý. Vì vậy: hệ thống chỉ PHÂN TÍCH forex/vàng như dữ liệu tham chiếu vĩ mô,
  tuyệt đối không lập kế hoạch vào lệnh forex, không gợi ý nền tảng giao dịch.
- Vàng vật chất SJC/nhẫn trơn và tỷ giá USD/VND: được phân tích bình thường
  (tài sản hợp pháp), nhưng nhắc chênh lệch giá trong nước ↔ thế giới.

## Dùng forex làm dữ liệu tham chiếu cho cổ phiếu VN

- DXY mạnh lên / tỷ giá USD/VND căng → áp lực khối ngoại bán ròng, xấu cho
  nhóm vay USD (điện, hàng không), tốt cho xuất khẩu (thủy sản, dệt may, gỗ).
- Giá vàng thế giới (TVC:GOLD) tăng mạnh → tâm lý phòng thủ, chú ý PNJ.
- Ký hiệu tra cứu qua MCP: `coin_analysis(symbol="EURUSD", exchange="oanda")`,
  `XAUUSD`/`GOLD` → tự map sang TVC:GOLD; DXY → TVC:DXY.

## Khung phân tích khi được hỏi trực tiếp về forex/vàng

1. Xu hướng 1D + 1W (EMA20/50, cấu trúc đỉnh đáy).
2. Sự kiện lịch: Fed/FOMC, CPI Mỹ, NFP — nêu ngày giờ VN.
3. Mức kỹ thuật: hỗ trợ/kháng cự gần nhất, ATR.
4. Kết luận dạng kịch bản (nếu-thì), kèm tác động sang chứng khoán VN.
5. Luôn kết bằng: phân tích tham khảo, không phải khuyến nghị giao dịch forex.
