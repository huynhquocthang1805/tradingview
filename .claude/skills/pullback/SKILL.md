---
name: pullback
description: Logic pullback và tiếp diễn xu hướng cho chứng khoán Việt Nam — mua nhịp điều chỉnh về hỗ trợ trong xu hướng tăng. Dùng khi người dùng nhắc "pullback", "điều chỉnh", "về hỗ trợ", "mua nhịp chỉnh", "tiếp diễn xu hướng".
---

# Kỹ năng: Pullback & tiếp diễn xu hướng (thị trường VN)

## Định nghĩa setup

Mua nhịp điều chỉnh CHỈ trong xu hướng tăng còn nguyên vẹn:

1. **Xu hướng**: EMA20 > EMA50 trên 1D, giá đã tăng ≥ 15% từ đáy gần nhất
   (có sóng để hồi); cấu trúc đỉnh-đáy sau cao hơn trước.
2. **Nhịp chỉnh lành mạnh**: giá lùi về EMA20 (±2%) hoặc đỉnh nền cũ,
   mức chỉnh ≤ 50% sóng tăng gần nhất; khối lượng phiên chỉnh NHỎ hơn
   trung bình 20 phiên (chỉnh cạn cung, không phải phân phối).
3. **Động lượng**: RSI giữ vùng 40–55, không gãy dưới 40; MACD histogram
   co lại nhưng chưa đảo cấu trúc tuần.
4. **Nến kích hoạt**: nến đảo chiều tại hỗ trợ (rút chân/bao trùm tăng)
   hoặc phiên tăng lại vượt đỉnh nến chỉnh gần nhất.

## Quy trình thực hiện

1. `vn_setup_scan(setup="pullback", exchange=...)` → danh sách thô.
2. Ứng viên điểm ≥ 55: `vn_stock_analysis` khung 1D + 1h để tìm nến kích hoạt;
   khung 1W xác nhận xu hướng lớn chưa gãy.
3. Đối chiếu 4 điều kiện; thiếu dữ kiện nào ghi rõ "chưa xác nhận".
4. Đủ điều kiện → `vn_trade_plan` với hiệu chỉnh pullback:
   - Vùng mua = quanh EMA20/hỗ trợ, KHÔNG mua khi giá còn rơi chưa có nến kích hoạt.
   - Dừng lỗ: dưới đáy nhịp chỉnh (hoặc 1.5×ATR — lấy mức gần hơn).
   - Mục tiêu 1 = đỉnh cũ; chỉ đặt mục tiêu xa hơn khi vượt đỉnh có khối lượng.
5. Nhắc ràng buộc T+2.5: vào ở hỗ trợ nghĩa là nếu hỗ trợ gãy ngay T+1,
   chỉ thoát được từ chiều T+2 — vì vậy yêu cầu nến kích hoạt rõ, không bắt dao rơi.

## Mẫu đầu ra

```
👀 [MÃ] — Pullback về [EMA20/hỗ trợ …] trong xu hướng tăng
Điều kiện: xu hướng ✅ | nhịp chỉnh ✅/❌ | động lượng ✅/❌ | nến kích hoạt ✅/❌
Vùng mua: … – … | Dừng lỗ: … | Mục tiêu: T1 (đỉnh cũ) … / T2 … | R:R: …
Tin cậy: …% | Sai kịch bản khi: đóng cửa dưới … (gãy hỗ trợ/EMA50)
```

## Cấm kỵ

- Không "pullback" trong xu hướng giảm (đó là bắt dao rơi). EMA20 < EMA50 → bỏ.
- Không trung bình giá khi nhịp chỉnh sâu hơn dự kiến — đó là tín hiệu sai kịch bản.
