# Hướng Dẫn Chạy Chi Tiết — Từ Số 0 Đến Khi Tool Hiện Ra

> Mục tiêu: mở Claude Code tại `D:\trading\he-thong-giao-dich`, gõ `/mcp`
> và thấy server **tradingview** với 8 tool `vn_*` sẵn sàng.
> Toàn bộ lệnh chạy trong **PowerShell** (Start → gõ "PowerShell").

## Bước 0 — Cài công cụ nền (một lần duy nhất)

Kiểm tra đã có gì:
```powershell
python --version     # cần 3.10 – 3.13
git --version        # cần Git for Windows (kèm Git Bash cho hooks)
```
Thiếu cái nào thì cài:
- Python: https://www.python.org/downloads/ → khi cài **tick "Add python.exe to PATH"**
- Git for Windows: https://git-scm.com/download/win (mặc định là đủ)

Cài **uv** (trình chạy MCP server):
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Cài **Claude Code** (chọn 1 trong 2):
```powershell
irm https://claude.ai/install.ps1 | iex          # bản cài native (khuyến nghị)
# hoặc nếu đã có Node.js:  npm install -g @anthropic-ai/claude-code
```
⚠️ **Đóng PowerShell và mở lại** sau khi cài để PATH nhận `uv`/`claude`.

## Bước 1 — Cài gói dữ liệu cho scripts

```powershell
cd D:\trading\he-thong-giao-dich
pip install -e tradingview-mcp
```
Chờ cài xong (feedparser, httpx, mcp, requests, tradingview-screener, tradingview-ta).

## Bước 2 — Tự kiểm tra 5 bài (cần internet)

```powershell
python scripts\verify_data.py
```
Kết quả mong đợi:
```
✅ PASS  1. Import gói tradingview-mcp
✅ PASS  2. Validator ánh xạ sàn VN
✅ PASS  3. Kết nối scanner (VNINDEX) — VNINDEX = 1,xxx.xx
✅ PASS  4. Phân tích HOSE:FPT
✅ PASS  5. Quét breakout HOSE (top 3)
─── 5/5 bài đạt ───
```
Nếu bài 3-5 FAIL → kiểm tra internet/tường lửa tới `scanner.tradingview.com`.

## Bước 3 — Chạy thử MCP server bằng tay (xác nhận uv hoạt động)

```powershell
uv --directory tradingview-mcp run tradingview-mcp
```
Lần đầu uv sẽ tự tạo môi trường và tải thư viện (~30-60s). Server chạy đúng khi
màn hình **đứng im chờ lệnh** (giao thức stdio). Nhấn `Ctrl+C` để thoát.
Nếu báo lỗi ở bước này → gửi nguyên văn lỗi cho Claude để sửa.

## Bước 4 — Mở Claude Code và nhận tool

```powershell
cd D:\trading\he-thong-giao-dich
claude
```
Lần đầu tiên:
1. `claude` sẽ yêu cầu **đăng nhập** → làm theo hướng dẫn trên màn hình.
2. Hỏi **"Do you trust this folder?"** → chọn **Yes**.
3. Hỏi cho phép **MCP server "tradingview" trong .mcp.json** → chọn
   **"Use this and all future MCP servers in this project"** (hoặc Yes).
   (settings.json đã bật `enableAllProjectMcpServers` nên thường tự duyệt.)

Kiểm tra tool đã hiện:
```
/mcp
```
Phải thấy `tradingview ✔ connected` — bấm vào xem danh sách có
`vn_market_overview, vn_stock_analysis, vn_trade_plan, vn_setup_scan,
vn_candle_scan, vn_fundamentals, vn_suggest_stocks, vn_backtest` (+ ~40 tool gốc).

## Bước 5 — Lệnh đầu tiên

Gõ thử trong Claude Code:
```
/scan breakout hose          ← quét setup theo quy trình chuẩn
/goi-y hose 5                ← gợi ý tích hợp vĩ mô + nến + cơ bản + tin tức
phân tích FPT khung ngày     ← hỏi tự nhiên, Claude tự gọi vn_stock_analysis
```
Chọn kiểu trả lời cô đọng (tùy thích): `/output-style` → **Terse Trading**.

## Bước 6 — (Tùy chọn) Backtest & báo cáo tự động

```powershell
pip install vnstock                                        # nguồn dữ liệu lịch sử
python scripts\backtest_vn.py --strategy breakout --symbols watchlist --start 2021-01-01
python scripts\backtest_vn.py --strategy candle --symbols FPT,HPG,SSI

# Báo cáo tự động 15:10 các ngày trong tuần:
schtasks /Create /SC WEEKLY /D MON,TUE,WED,THU,FRI /TN "HTGD-BaoCaoChieu" /TR "D:\trading\he-thong-giao-dich\scripts\chay-bao-cao.bat" /ST 15:10
# Báo cáo nằm ở data\reports\  ·  Gỡ lịch: schtasks /Delete /TN "HTGD-BaoCaoChieu" /F
```

## Xử lý sự cố nhanh

| Triệu chứng | Nguyên nhân & cách sửa |
|---|---|
| `uv : The term 'uv' is not recognized` | Chưa mở lại PowerShell sau cài, hoặc cài lại uv (Bước 0) |
| `python` không nhận | Cài lại Python, tick "Add to PATH", mở lại PowerShell |
| `/mcp` báo `tradingview ✘ failed` | Chạy Bước 3 bằng tay để xem lỗi thật; thường do uv chưa có hoặc mạng chặn |
| verify_data bài 3 FAIL | Tường lửa/proxy chặn `scanner.tradingview.com` — thử mạng khác |
| Hooks báo lỗi `bash` | Cài Git for Windows; hoặc sửa `.claude/settings.local.json` theo mẫu trong file (đổi hook sang `python scripts/...`) |
| Statusline không hiện | Cùng nguyên nhân bash — xử lý như trên |
| Tool chạy nhưng chậm lần đầu | Bình thường: uv tạo env + scanner cache lần đầu |

## Nhắc lại nguyên tắc

Hệ thống **chỉ dự đoán** — không có chức năng đặt lệnh, không nhập mật khẩu/OTP
OCB Invest vào bất kỳ đâu trong thư mục này. Lệnh mua bán do bạn tự thao tác
trên https://invest.ocbs.com.vn.
