# Hệ Thống Giao Dịch — OCB Invest (HOSE/HNX/UPCOM)

Workspace Claude Code hoàn chỉnh cho phân tích & **dự đoán** chứng khoán
Việt Nam, xây trên TradingView MCP server (đã kiểm tra bảo mật).
**Hệ thống không bao giờ đặt lệnh** — bạn tự thao tác trên
[OCB Invest](https://invest.ocbs.com.vn/mkt-view/market_analyze).

## Cài đặt (Windows, một lần)

```powershell
# 1) Yêu cầu: Python 3.10+, Git (kèm Git Bash), Claude Code, và uv
#    cài uv:  powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 2) Giải nén/đặt thư mục này, ví dụ: D:\trading\he-thong-giao-dich

# 3) Cài gói dữ liệu cho scripts (hooks/statusline vẫn chạy nếu bỏ qua bước này)
cd D:\trading\he-thong-giao-dich
pip install -e tradingview-mcp

# 4) Tự kiểm tra 5 bài (cần internet):
python scripts\verify_data.py

# 5) Mở Claude Code tại thư mục này:
claude
#    → chấp thuận MCP server "tradingview" (chạy qua uv, cấu hình .mcp.json)
#    → gõ /scan để quét thử; /output-style chọn "Terse Trading" nếu thích cô đọng
```

Không có Git Bash? Sửa `.claude/settings.local.json` theo mẫu trong file
(đổi lệnh hook/statusline sang dạng `python scripts/...`).

## Ánh xạ cấu trúc (theo ảnh thiết kế)

| Trong ảnh | Trong repo này | Ghi chú |
|---|---|---|
| `RISK.md` | `RISK.md` | Quy tắc rủi ro cốt lõi — được CLAUDE.md nạp tự động |
| `RISK.local.md` | `RISK.local.md` | Ghi đè cá nhân, đã .gitignore |
| `.gitignore` | `.gitignore` | Khóa API & tệp cục bộ |
| `broken.json` (broker) | `broker.json` + `.mcp.json` | Hồ sơ OCBS (execution: disabled) + cấu hình MCP server tại thư mục gốc |
| `.trading/` | `.claude/` | Thư mục Claude Code đọc theo chuẩn chính thức |
| `hooks/PreMarket.sh` | `.claude/hooks/PreMarket.sh` | Nạp bối cảnh trước phiên (SessionStart) |
| `hooks/PostTrade.sh` | `.claude/hooks/PostTrade.sh` | Ghi nhật ký sau mỗi vn_trade_plan (PostToolUse) |
| `hooks/EndOfDay.sh` | `.claude/hooks/EndOfDay.sh` | Lưu trạng thái (SessionEnd) |
| `commands/scan.md` | `.claude/commands/scan.md` | `/scan` — watchlist, xếp hạng setup, cơ hội, cờ hiệu |
| `skills/breakout` | `.claude/skills/breakout/SKILL.md` | Phát hiện mô hình breakout |
| `skills/pullback` | `.claude/skills/pullback/SKILL.md` | Logic pullback & tiếp diễn xu hướng |
| `agents/market-researcher.md` | `.claude/agents/market-researcher.md` | Tin tức, chất xúc tác, cấu trúc thị trường |
| `agents/risk-manager.md` | `.claude/agents/risk-manager.md` | Quy mô, rủi ro, quyền phủ quyết |
| `agents/journal-analyzer.md` | `.claude/agents/journal-analyzer.md` | Đánh giá dự đoán, phát hiện sai sót |
| `output-styles/terse.md` | `.claude/output-styles/terse.md` | Chỉ ý tưởng giao dịch, không bình luận |
| `plugins/alerts/` | `.claude/plugins/alerts/` | Cảnh báo giá, lịch sự kiện (read-only) |
| `rules/forex.md` | `.claude/rules/forex.md` | Chỉ áp dụng cho câu hỏi forex |
| `statusline` | `.claude/statusline.sh` + `scripts/statusline.py` | Bảng điều khiển: phiên, VNINDEX, dự đoán mở |
| `settings.json` | `.claude/settings.json` | Quyền (deny thực thi/bí mật), hooks, statusline |
| `settings.local.json` | `.claude/settings.local.json` | Cá nhân, đã .gitignore |

## Sử dụng hằng ngày

1. Mở `claude` trong thư mục → PreMarket hook tự nạp bối cảnh phiên.
2. `/scan breakout hose` (hoặc `pullback`, `volume`; sàn `hnx`/`upcom`);
   `/goi-y hose 5` để nhận gợi ý tích hợp đa lớp kèm kiểm tra tin tức.
3. Hỏi sâu một mã: "phân tích FPT khung ngày" → Claude dùng `vn_stock_analysis`;
   xin kế hoạch: "lên kế hoạch cho FPT, vốn 200tr, rủi ro 1%" → `vn_trade_plan`
   (tự ghi nhật ký qua PostTrade hook).
4. Thẩm định: "nhờ risk-manager duyệt kế hoạch này".
5. Cuối tuần: "nhờ journal-analyzer tổng kết nhật ký".
6. Cập nhật universe mã: `python scripts/update_symbols.py --write`.
7. **Backtest** thuật toán trên lịch sử (cần `pip install vnstock`, hoặc CSV
   trong `data/history/` — có sẵn `DEMO.csv` mẫu):
   `python scripts/backtest_vn.py --strategy breakout --symbols watchlist`
8. **Báo cáo tự động sau phiên** (15:10, thứ 2-6) — đăng ký một lần
   (PowerShell/CMD với quyền thường):
   ```
   schtasks /Create /SC WEEKLY /D MON,TUE,WED,THU,FRI /TN "HTGD-BaoCaoChieu" /TR "D:\trading\he-thong-giao-dich\scripts\chay-bao-cao.bat" /ST 15:10
   ```
   Báo cáo rơi vào `data\reports\YYYY-MM-DD.md`; muốn có lớp tin tức + thẩm
   định rủi ro thì mở Claude chạy `/goi-y`. Gỡ lịch: `schtasks /Delete /TN "HTGD-BaoCaoChieu" /F`.

## MCP tools chính (prediction-only)

`vn_market_overview` · `vn_stock_analysis` · `vn_trade_plan` · `vn_setup_scan`
· `vn_candle_scan` (mô hình nến) · `vn_fundamentals` (cơ bản vi mô)
· `vn_suggest_stocks` (gợi ý tích hợp: chế độ thị trường → setup → nến → cơ bản)
· `vn_backtest` (kiểm chứng lịch sử chuẩn VN: vào giá mở T+1, khóa T+2.5,
mô phỏng nằm sàn kẹt stop, phí + thuế — research-only)
— cùng ~40 tool gốc của tradingview-mcp (nhận `exchange="hose"/"hnx"/"upcom"`).

Lệnh tổng hợp mạnh nhất: **`/goi-y`** — thêm lớp tin tức VN/thế giới
(market-researcher) và thẩm định rủi ro (risk-manager) lên trên phần định lượng.

## Bảo mật

Xem `BAO-CAO-BAO-MAT.md`: kết quả audit repo, các lớp khóa "không giao dịch",
và việc đã tắt proxy bên thứ ba. Tuyệt đối không đặt thông tin đăng nhập
OCB Invest vào bất kỳ tệp nào trong thư mục này.
