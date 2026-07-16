# RISK.md — Quy Tắc Rủi Ro Cốt Lõi

> Tệp này là LUẬT. Mọi dự đoán, kế hoạch giao dịch và kết quả quét đều phải
> được đối chiếu với các quy tắc dưới đây trước khi trình bày cho người dùng.
> Ghi đè cá nhân đặt ở `RISK.local.md` (không commit).

## 0. Nguyên tắc tối thượng

1. **Chỉ dự đoán — không giao dịch.** Hệ thống không có và không được thêm
   bất kỳ đường đặt lệnh nào. Người dùng tự thao tác trên OCB Invest.
2. Không dự đoán nào được trình bày như sự chắc chắn. Luôn kèm:
   độ tin cậy (%), bằng chứng, và **điều kiện sai kịch bản**.
3. Bảo toàn vốn đứng trên lợi nhuận. Khi nghi ngờ → đứng ngoài.

## 1. Giới hạn vị thế (Position Limits)

| Quy tắc | Ngưỡng |
|---|---|
| Rủi ro mỗi ý tưởng (khoảng cách vào lệnh → dừng lỗ) | **1% NAV** (tối đa 2% khi tín hiệu A+) |
| Tỷ trọng tối đa một mã | **20% NAV** |
| Số mã nắm giữ đồng thời | **≤ 5 mã** |
| Tỷ trọng một nhóm ngành | ≤ 40% NAV |
| Tiền mặt tối thiểu | ≥ 20% NAV (thị trường xấu: ≥ 50%) |
| Không dùng margin khi | VNINDEX dưới MA50 hoặc drawdown tuần > 3% |

## 2. Mức Drawdown (ngắt mạch)

| Mức | Hành động bắt buộc |
|---|---|
| Lỗ ngày ≥ 3% NAV | Dừng mở vị thế mới đến hết phiên kế tiếp |
| Lỗ tuần ≥ 7% NAV | Hạ toàn bộ về ≤ 50% cổ phiếu, chạy journal-analyzer tìm lỗi |
| Drawdown từ đỉnh ≥ 15% | Flat 2 tuần — chỉ paper-trade, xem lại toàn bộ quy trình |
| 3 lệnh thua liên tiếp | Giảm 50% quy mô rủi ro cho 5 lệnh kế tiếp |

## 3. Logic dừng lỗ (Stop-loss)

- Dừng lỗ kỹ thuật mặc định: **1.5 × ATR(14)** dưới giá vào (làm tròn bước giá).
- Dừng lỗ cứng tuyệt đối: **-7%** so với giá vào — tương đương 1 phiên sàn
  HOSE; chạm là thoát, không trung bình giá xuống.
- Dừng lỗ thời gian: sau **10 phiên** không tiến triển theo kịch bản → thoát.
- **Ràng buộc T+2.5**: cổ phiếu mua hôm nay chỉ bán được từ phiên chiều T+2.
  Vì vậy: (a) không vào lệnh mới chỉ vì tín hiệu intraday yếu; (b) kích thước
  vị thế phải chịu được 2 phiên biến động hết biên độ (-14% HOSE là kịch bản
  xấu nhất lý thuyết); (c) ưu tiên vào lệnh đầu phiên sáng để "đồng hồ T+"
  chạy sớm.
- Biên độ trần/sàn (HOSE ±7%, HNX ±10%, UPCOM ±15%): mục tiêu/dừng lỗ trong
  ngày không thể vượt trần/sàn — kế hoạch phải ghi rõ giá trần/sàn ước tính.

## 4. Điều kiện vào lệnh (bộ lọc tối thiểu)

- Thanh khoản: GTGD trung bình 20 phiên ≥ **5 tỷ VND** (UPCOM: ≥ 3 tỷ).
- Không vào mã đang trong diện cảnh báo/kiểm soát/hạn chế giao dịch.
- Không mua đuổi khi giá cách điểm mua chuẩn > 2% hoặc RSI(14) > 75.
- Không vào lệnh mới trong phiên ATC trừ khi đó là kế hoạch từ trước.
- Tránh vào mới 2 phiên trước kỳ đáo hạn phái sinh (thứ Năm tuần 3) nếu
  mã thuộc VN30; tránh các phiên cơ cấu ETF lớn.

## 5. Quy mô theo độ tin cậy

| Độ tin cậy dự đoán | Rủi ro cho phép |
|---|---|
| ≥ 80% + xác nhận đa khung | 1.5–2% NAV |
| 65–79% | 1% NAV |
| 50–64% | 0.5% NAV hoặc chỉ theo dõi |
| < 50% | Không giao dịch — chỉ ghi watchlist |

## 6. Kiểm tra trước mỗi kế hoạch (checklist bắt buộc)

1. Xu hướng VNINDEX/VN30 cùng chiều với lệnh? (không long khi index gãy MA20 dốc xuống)
2. Điểm vào, dừng lỗ, mục tiêu đã làm tròn **bước giá** và nằm trong biên độ?
3. R:R tại mục tiêu 2 ≥ **1.5**?
4. Khối lượng đề xuất là bội số lô 100 và rủi ro ≤ mục 1?
5. Lịch sự kiện (KQKD, cổ tức, họp ĐHCĐ, số liệu vĩ mô) trong 5 phiên tới?
6. Đã ghi nhật ký dự đoán với invalidation rõ ràng?

## 7. Điều cấm tuyệt đối

- Đặt lệnh tự động, kết nối API broker, hay lưu thông tin đăng nhập. **Cấm.**
- Trung bình giá xuống vị thế đang lỗ quá mức dừng lỗ. **Cấm.**
- Dùng đòn bẩy để "gỡ". **Cấm.**
- Trade theo tin đồn không kiểm chứng được nguồn. **Cấm.**
