---
name: mo-hinh-nen
description: Kiến thức mô hình nến Nhật và cách dự đoán dựa vào hình thái nến cho chứng khoán Việt Nam — nhận diện qua vn_candle_scan, xếp độ tin cậy, xác nhận khối lượng, đặc thù nến trần/sàn. Dùng khi người dùng hỏi về nến, mô hình nến, hình thái giá, đảo chiều, Sao Mai/Sao Hôm, nhấn chìm, búa, doji.
---

# Kỹ năng: Dự đoán theo mô hình nến (thị trường VN)

## Công cụ

- `vn_candle_scan(exchange=...)` — quét cả sàn tìm mã có mô hình nến hôm nay.
- `vn_candle_scan(symbol="FPT")` — đọc chi tiết 1 mã: cờ mô hình + hình thái
  OHLC (thân/bóng %) kèm cách đọc tiếng Việt.
- Kết hợp `vn_stock_analysis` (xu hướng, RSI, khối lượng) để xác nhận.

## Nguyên tắc vàng khi đọc nến

1. **Nến chỉ có nghĩa TẠI VỊ TRÍ quan trọng**: hỗ trợ/kháng cự, EMA20/50,
   đỉnh/đáy nền, sau chuỗi tăng/giảm dài. Búa giữa vùng trống = nhiễu.
2. **Khối lượng là thẩm phán**: đảo chiều tăng cần khối lượng phiên tín hiệu
   ≥ trung bình 20 phiên. Nến đẹp + khối lượng cạn = nghi ngờ.
3. **Chờ nến xác nhận** với mô hình 1 nến (búa, doji): vào ở nến kế tiếp khi
   vượt đỉnh nến tín hiệu, không vào ngay khi thấy mô hình.
4. **Khung càng lớn càng tin cậy**: 1W > 1D >> intraday. Với swing VN dùng 1D,
   xác nhận 1W.

## Bảng độ tin cậy (đã mã hóa trong CANDLE_COLUMNS, trọng số 3>2>1)

| Nhóm | Mô hình | Hàm ý | Ghi chú VN |
|---|---|---|---|
| 3 nến (mạnh nhất) | Sao Mai / Sao Hôm | đảo chiều tăng/giảm | đáng tin nhất sau chuỗi ≥ 5 phiên một chiều |
| 3 nến | Ba chàng lính trắng / Ba con quạ đen | tiếp diễn mạnh | cẩn thận: 3 lính trắng sát trần dễ bị chốt lời T+ |
| 2 nến | Nhấn chìm tăng/giảm | đảo chiều | nến 2 phải nhấn chìm cả THÂN nến 1, khối lượng lớn |
| 2 nến | Harami, Kicking | đảo chiều yếu hơn | cần nến 3 xác nhận |
| 1 nến | Búa, Búa ngược, Doji chuồn chuồn | đảo chiều tăng tiềm năng | "rút chân" — đo bằng shape: bóng dưới ≥ 55% biên độ |
| 1 nến | Sao băng, Người treo, Doji bia mộ | đảo chiều giảm tiềm năng | bóng trên dài tại đỉnh = phân phối |
| 1 nến | Marubozu trắng/đen | lực một chiều | trắng ở nền = tốt; đen thủng hỗ trợ = thoát |
| 1 nến | Doji, Con xoay | lưỡng lự | chỉ có nghĩa tại đỉnh/đáy sau sóng dài |

## Đặc thù nến thị trường Việt Nam (khác sách vở)

- **Nến trần/sàn** (±7% HOSE): nến trần khối lượng nhỏ + dư mua lớn = hưng phấn
  còn tiếp diễn; nến trần khối lượng ĐỘT BIẾN = coi chừng phân phối đỉnh.
  Chuỗi sàn liên tiếp mất thanh khoản: KHÔNG bắt đáy theo mô hình nến —
  chờ phiên "giải cứu" khối lượng lớn + rút chân.
- **ATC làm méo nến ngày**: 15 phút ATC có thể tạo bóng giả (kéo/đạp chốt NAV,
  cơ cấu ETF). Mô hình hình thành CHỈ nhờ ATC → giảm 1 bậc tin cậy.
- **T+2.5**: tín hiệu nến 1D cho điểm vào ngày mai — kịch bản phải chịu được
  2 phiên trước khi bán được. Mô hình 1 nến đơn lẻ KHÔNG đủ làm căn cứ vào lệnh
  (RISK.md 4) — phải cộng hưởng với setup breakout/pullback.
- Nến "rút chân" phiên đáo hạn phái sinh (thứ Năm tuần 3) thường là nhiễu kỹ thuật.

## Quy trình chuẩn khi được hỏi "nến mã X nói gì?"

1. `vn_candle_scan(symbol=X)` → mô hình + shape.
2. `vn_stock_analysis(X)` → vị trí giá so EMA20/50, RSI, xu hướng.
3. Đánh giá: mô hình gì + tại vị trí nào + khối lượng ra sao → kết luận
   dạng kịch bản nếu-thì với mức kích hoạt/phủ định cụ thể (làm tròn bước giá).
4. Nếu tín hiệu đáng giao dịch → đề nghị chạy tiếp `vn_trade_plan` và ghi nhật ký.

## Từ điển 30+ mô hình (đối chiếu từ điển DSC — dsc.com.vn, hiệu chỉnh VN)

Toàn bộ mô hình dưới đây được **mã hóa thành bộ nhận diện OHLC đa nến**
(`vn_candle_patterns.py`) chạy trên dữ liệu lịch sử — không chỉ là mô tả chữ.

**Đảo chiều TĂNG** (xuất hiện sau xu hướng giảm mới có giá trị):
Búa · Búa ngược · Doji chuồn chuồn · Nhấn chìm tăng · Đường xuyên (Piercing
Line — đóng trên trung điểm nến đen, yếu hơn nhấn chìm) · Harami tăng ·
Harami chữ thập tăng · Sao Mai · Sao Mai Doji (mạnh hơn Sao Mai thường) ·
Ba chàng lính trắng · Em bé bị bỏ rơi tăng (cần gap 2 phía — RẤT hiếm ở VN) ·
Stick Sandwich (2 nến đen kẹp 1 trắng, đóng cửa bằng nhau = hỗ trợ cứng).

**Đảo chiều GIẢM** (sau xu hướng tăng):
Người treo cổ · Sao băng · Doji bia mộ · Nhấn chìm giảm · Mây đen che phủ
(đóng dưới trung điểm nến trắng) · Harami giảm · Harami chữ thập giảm ·
Sao Hôm · Ba con quạ đen · Em bé bị bỏ rơi giảm · Gap tăng hai quạ đen
(Upside Gap Two Crows — gap lên rồi 2 nến đen = bull trap).

**Tiếp diễn xu hướng** (không phải đảo chiều — đừng nhầm):
Tăng 3 bước (Rising Three Methods, 5 nến) · Giảm 3 bước · GAP Tasuki
tăng/giảm (nến ngược chiều lấp một phần gap nhưng KHÔNG đóng hết gap →
xu hướng tiếp tục).

**Trung lập/lưỡng lự** (chỉ có nghĩa tại vùng giá quan trọng):
Doji · Doji chân dài · Con xoay · Marubozu (trắng = lực mua tuyệt đối,
đen = lực bán; ở VN marubozu kèm trần/sàn cần đọc theo dư mua/dư bán) ·
Nến thân dài/ngắn/bóng dài (đọc qua shape metrics của vn_candle_scan).

## Dự đoán TƯƠNG LAI từ dữ liệu QUÁ KHỨ — vn_pattern_stats (bắt buộc dùng)

Sách nói "Sao Mai đảo chiều tăng" — nhưng trên MÃ CỤ THỂ của bạn thì sao?
Tool `vn_pattern_stats(symbol, start)` trả lời bằng số liệu:

1. Quét toàn bộ lịch sử mã đó, tìm mọi lần từng mô hình xuất hiện.
2. Đo giá đi đâu 3/5/10 phiên SAU mỗi lần: `hit_rate` (% đúng hướng) và
   `avg_ret_pct` (lợi nhuận bình quân).
3. Báo mô hình nào đang ACTIVE ở nến mới nhất kèm chính thống kê lịch sử
   của nó trên chính mã đó → dự đoán có bằng chứng.

Quy tắc đọc kết quả:
- `hit_rate` ~50% = mô hình KHÔNG có lợi thế ở mã này, dù sách nói gì.
- `n < 10` lần xuất hiện = mẫu nhỏ, chỉ tham khảo, không dùng làm căn cứ chính.
- Ưu tiên mô hình có hit_rate ≥ 60% VÀ avg_ret cùng dấu VÀ n ≥ 10.
- Kết hợp: mô hình active + thống kê tốt + đúng vị trí (hỗ trợ/kháng cự,
  RISK.md 4 lớp xác nhận) → mới đưa vào kế hoạch, và vẫn phải qua risk-manager.

Ví dụ quy trình khi người dùng hỏi "nến FPT đang nói gì về tương lai?":
`vn_pattern_stats(symbol="FPT", start="2020-01-01")` → đọc active_on_last_bar
→ đối chiếu hit_rate lịch sử → `vn_stock_analysis` xác nhận vị trí/khối lượng
→ kết luận kịch bản nếu-thì kèm xác suất lịch sử + điều kiện sai kịch bản.
