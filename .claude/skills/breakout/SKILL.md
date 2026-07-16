---
name: breakout
description: Thiết lập phát hiện mô hình breakout cho chứng khoán Việt Nam (HOSE/HNX/UPCOM) — nhận diện, thẩm định, lên kế hoạch theo dõi. Dùng khi người dùng nhắc "breakout", "vượt đỉnh", "vượt kháng cự", "phá nền".
---

# Kỹ năng: Phát hiện & thẩm định Breakout (thị trường VN)

## Định nghĩa setup

Breakout hợp lệ trên khung 1D cần **đủ 4 lớp**:

1. **Nền giá**: tích lũy ≥ 4 tuần, biên độ nền < 15%, thanh khoản cạn dần
   về cuối nền (khối lượng dưới trung bình 20 phiên).
2. **Điểm phá**: đóng cửa vượt đỉnh nền / kháng cự với biên ≥ 1 bước giá
   nhưng chưa quá 3% (mua đuổi > 3% là vi phạm RISK.md 4).
3. **Xác nhận khối lượng**: khối lượng phiên phá ≥ 1.5× trung bình 20 phiên.
   Không có khối lượng → coi là phá giả cho tới khi chứng minh ngược lại.
4. **Bối cảnh**: VNINDEX/VN30 không trong trạng thái "GIẢM"; nhóm ngành
   của mã có ít nhất 1 mã dẫn dắt khác cùng tín hiệu.

## Quy trình thực hiện

1. Gọi `vn_setup_scan(setup="breakout", exchange=...)` lấy danh sách thô.
2. Với mỗi ứng viên điểm ≥ 55: gọi `vn_stock_analysis` khung 1D **và 1W**
   — cấu trúc tuần phải không kháng cự ngay trên đầu (< 5%).
3. Kiểm tra 4 lớp trên; lớp nào thiếu dữ liệu phải ghi "chưa xác nhận được",
   không được suy diễn có lợi.
4. Đạt ≥ 3/4 lớp → gọi `vn_trade_plan`; điều chỉnh:
   - Điểm mua chuẩn = giá phá ± 1%; KHÔNG mua nếu giá đã chạy > 3% từ điểm phá.
   - Dừng lỗ: dưới đỉnh nền cũ hoặc 1.5×ATR — lấy mức GẦN hơn với giá vào.
   - Chú ý trần biên độ: nếu giá đã sát trần (±7% HOSE), điểm mua chờ nhịp
     rũ đầu phiên kế tiếp thay vì đuổi trần.
5. Kết luận theo mẫu đầu ra bên dưới và ghi nhật ký nếu người dùng chốt theo dõi.

## Mẫu đầu ra

```
🚩 [MÃ] — Breakout [tên nền/kháng cự]
Lớp xác nhận: nền ✅ | điểm phá ✅ | khối lượng ✅/❌ | bối cảnh ✅/❌
Vùng mua: … – … | Dừng lỗ: … (-…%) | Mục tiêu: T1 … / T2 … | R:R(T2): …
Tin cậy: …% | Sai kịch bản khi: đóng cửa dưới … / khối lượng phân phối …
Lưu ý T+2.5: chịu được 2 phiên biến động trước khi bán được.
```

## Cấm kỵ

- Không gọi breakout khi chỉ có nến xanh dài mà không có nền.
- Không nâng mục tiêu khi chưa qua T1. Không hạ dừng lỗ trong mọi trường hợp.
