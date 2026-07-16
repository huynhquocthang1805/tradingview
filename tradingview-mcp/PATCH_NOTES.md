# Vietnam / OCB Invest Extension — Patch Notes

Branch: `vietnam-ocbs-extension` (base: upstream `main`, atilaahmettaner/tradingview-mcp)

Toàn bộ thay đổi đều **chỉ đọc dữ liệu (read-only)** — không thêm bất kỳ khả
năng đặt lệnh, kết nối broker hay xử lý thông tin đăng nhập nào.

## Files changed

| File | Change |
|---|---|
| `src/tradingview_mcp/core/utils/validators.py` | Thêm `hose`/`hnx`/`upcom`/`vn` vào `STOCK_EXCHANGES`, `EXCHANGE_SCREENER` (→ market `vietnam`), `_EXCHANGE_TV_PREFIX`; alias chỉ số `VNINDEX`, `VN30`, `HNXINDEX`. |
| `src/tradingview_mcp/coinlist/hose.txt` | **New** — 102 mã HOSE thanh khoản cao (VN30 + midcap). |
| `src/tradingview_mcp/coinlist/hnx.txt` | **New** — 28 mã HNX thanh khoản cao. |
| `src/tradingview_mcp/coinlist/upcom.txt` | **New** — 20 mã UPCOM thanh khoản cao. |
| `src/tradingview_mcp/core/services/vietnam_service.py` | **New** — vi cấu trúc thị trường VN (biên độ ±7/10/15%, bước giá, lô 100, T+2.5, lịch phiên ICT) + 4 hàm phân tích. |
| `src/tradingview_mcp/server.py` | Đăng ký 4 MCP tools: `vn_market_overview`, `vn_stock_analysis`, `vn_trade_plan`, `vn_setup_scan`. |
| `tests/unit/test_vietnam.py` | **New** — 28 test hermetic (không mạng): validator, tick/band math, lịch phiên, pipeline phân tích (mock upstream), sizing theo lô. |

## Effects on existing tools

Nhờ ánh xạ validator, các tool sẵn có (`top_gainers`, `bollinger_scan`,
`rating_filter`, `coin_analysis`, `volume_breakout_scanner`,
`multi_timeframe_analysis`, …) giờ nhận `exchange="hose"|"hnx"|"upcom"`
và tự route sang `scanner.tradingview.com/vietnam/scan`.

## Update 2 — Lớp tích hợp nến / cơ bản / gợi ý (cùng nhánh)

| File | Change |
|---|---|
| `vietnam_service.py` | Thêm: `CANDLE_COLUMNS` (23 cột Candle.* của scanner, tên tiếng Việt + trọng số), `vn_candle_scan` (quét sàn hoặc đọc 1 mã kèm hình thái OHLC), `vn_fundamentals` (cột cơ bản core+extended, một cột hỏng không làm hỏng truy vấn), `_market_regime` (VNINDEX+VN30 → risk_on/neutral/risk_off), `vn_suggest_stocks` (điểm hợp nhất 45% setup + 30% nến + 25% cơ bản × hệ số chế độ; trường news_check nhắc lớp tin tức do agent đảm nhận). |
| `server.py` | Đăng ký 3 tool mới: `vn_candle_scan`, `vn_fundamentals`, `vn_suggest_stocks` (tổng 7 tool vn_*). |
| `tests/unit/test_vietnam.py` | +15 test (nến/bias/shape, fundamentals merge, regime, suggest ranking & hệ số risk_off). |

Lưu ý kỹ thuật: cột `Candle.*`/cơ bản lấy qua `_scan_with_retry` (resilience có cache);
cột thiếu → bỏ qua êm, không ném lỗi.

## Update 3 — Engine backtest chuẩn thị trường VN (cùng nhánh)

| File | Change |
|---|---|
| `core/services/vn_backtest.py` | **New** — engine mô phỏng trung thực: tín hiệu tại close → vào giá MỞ CỬA T+1; bỏ lệnh nếu gap >3%/mở kịch trần; khóa T+2.5 (giữ ≥2 phiên, stop chạm khi chờ → `tplus_stop`); nằm sàn → stop không khớp, thoát trễ (`floor_delayed_stop`, đếm `floor_locked_events`); phí 0.15%/chiều + thuế bán 0.1%; sizing 1%NAV, lô 100. 3 chiến lược: breakout/pullback/candle. Nguồn dữ liệu pluggable: vnstock (tùy chọn) / CSV — không bắt buộc khi import. |
| `server.py` | Tool mới `vn_backtest` (symbols, strategy, start, source) — tổng 8 tool vn_*. |
| `tests/unit/test_vn_backtest.py` | **New** — 13 test hermetic dựng kịch bản: thắng chạm target trừ phí, T+ chặn thoát sớm, nằm sàn thoát trễ dưới stop, lọc gap mua đuổi, portfolio aggregate, CSV loader. |

## Update 4 — Từ điển mô hình nến đa-nến + thống kê dự báo (cùng nhánh)

| File | Change |
|---|---|
| `core/services/vn_candle_patterns.py` | **New** — 32 bộ nhận diện OHLC thuần (đối chiếu từ điển 30 mô hình DSC + chuẩn Nison, hiệu chỉnh VN: kiểm tra bối cảnh xu hướng 5 phiên, gap-hiếm): búa/sao băng/doji 4 biến thể/nhấn chìm/xuyên/mây đen/harami+cross/Sao Mai-Hôm (+Doji)/3 lính-quạ/em bé bỏ rơi/stick sandwich/tasuki gap/gap 2 quạ/tăng-giảm 3 bước/marubozu/con xoay. `pattern_forward_stats()`: đo hit-rate & lợi nhuận bình quân 3/5/10 phiên sau mỗi lần xuất hiện; `analyze_symbol_patterns()`: catalog + mô hình active ở nến cuối kèm thống kê lịch sử của chính mã đó. |
| `server.py` | Tool mới `vn_pattern_stats` — tổng 9 tool vn_*. |
| `tests/unit/test_vn_candle_patterns.py` | **New** — 15 test hermetic: từng nhóm detector (bối cảnh trend đúng/sai, piercing≠engulfing, doji nuốt biến thể), forward stats trên chuỗi dựng tay, active-pattern. |

## Test status

`pytest tests/unit` → **253 passed** (182 upstream + 71 mới), hermetic.

## Symbol lists maintenance

Danh sách mã là seed tuyển chọn. Chạy `python scripts/update_symbols.py`
(ở thư mục gốc hệ thống) để tự tải toàn bộ mã 3 sàn từ TradingView scanner
và ghi đè các file `coinlist/*.txt`.
