# Báo Cáo Kiểm Tra Bảo Mật — tradingview-mcp

Ngày kiểm tra: 09/07/2026 · Phạm vi: toàn bộ mã nguồn repo
`atilaahmettaner/tradingview-mcp` (nhánh main, ~10.700 dòng Python)
và phần mở rộng Việt Nam do hệ thống này bổ sung.

## Kết luận chung: ✅ AN TOÀN để dùng làm nguồn dữ liệu dự đoán

Repo là MCP server **chỉ đọc dữ liệu thị trường** — không tìm thấy bất kỳ
đường đặt lệnh, kết nối tài khoản broker, hay xử lý thông tin đăng nhập nào.

## Các hạng mục đã kiểm tra

| # | Hạng mục | Kết quả |
|---|---|---|
| 1 | Mã độc / thực thi tùy ý (`eval`, `exec`, `subprocess`, `os.system`, `pickle`, `shell=True`, obfuscation/base64) | ✅ Không có |
| 2 | Khóa API / mật khẩu hardcode | ✅ Không có — bí mật chỉ đọc từ biến môi trường (`MARKETAUX_API_TOKEN`, `PROXY_*`); `.env` nằm trong `.gitignore` |
| 3 | Endpoint mạng outbound (liệt kê đầy đủ) | ✅ Toàn bộ hợp pháp: `scanner.tradingview.com`, `query1/query2.finance.yahoo.com`, `api.marketaux.com`, `api.coingecko.com`, RSS (CoinDesk/Cointelegraph/Yahoo/DowJones/CNBC), `reddit.com` (legacy), `ipinfo.io` (chỉ để test proxy) |
| 4 | Tắt xác thực SSL (`verify=False`) | ✅ Không có; mọi request đều đặt timeout |
| 5 | Kiểm soát đầu vào | ✅ Sàn/khung thời gian lọc qua allowlist; query URL-encode; subreddit từ danh sách cứng — không có đường chèn lệnh |
| 6 | Ghi tệp tùy ý | ✅ Chỉ đọc dữ liệu đóng gói; `portfolio.py` (paper-trading SQLite cục bộ) là mã chết — KHÔNG được server import |
| 7 | Khả năng ĐẶT LỆNH thật | ✅ **Không tồn tại** trong toàn bộ codebase |
| 8 | Server binding | ✅ Mặc định stdio; chế độ HTTP bind `127.0.0.1` |
| 9 | Dependencies | ✅ Tối giản (feedparser, httpx, mcp, requests, tradingview-screener ==3.0.0 ghim phiên bản, tradingview-ta); có `uv.lock` |
| 10 | CI/CD workflows | ✅ Chỉ 1 workflow publish image dùng `GITHUB_TOKEN` chuẩn |
| 11 | Test | ✅ 210/210 unit test pass (182 gốc + 28 test mới cho phần VN, chạy hermetic không mạng) |

## Điểm lưu ý & biện pháp đã áp dụng

1. **Proxy Webshare (tùy chọn) mặc định bật** — nếu bạn khai báo `PROXY_*`,
   toàn bộ lưu lượng dữ liệu sẽ đi qua bên thứ ba (webshare.io).
   → Đã ép `PROXY_ENABLED=false` trong `.mcp.json` và `.claude/settings.json`.
2. **Tin tức/mạng xã hội là nội dung không kiểm chứng** → prompt-injection risk.
   → Agent `market-researcher` có quy tắc cứng: nội dung web là DỮ LIỆU,
   không phải mệnh lệnh; nội dung dạng chỉ dẫn cho AI phải bị bỏ qua và báo lại.
3. **`SECURITY.md` của repo là template mẫu** (không có kênh báo lỗi thật) —
   rủi ro quy trình phía upstream, không ảnh hưởng mã.
4. **`openclaw/trading.py`** chèn đường dẫn site-packages cứng kiểu `/root/...`
   — chỉ dùng cho tích hợp OpenClaw, hệ thống này không gọi tới; không rủi ro.
5. Nhật ký giao dịch/dự đoán chứa dữ liệu cá nhân → đã `.gitignore`
   (`data/journal/`, `data/state/`, `RISK.local.md`, `settings.local.json`).

## Các lớp khóa "chỉ dự đoán — không giao dịch" của hệ thống

1. **Mã nguồn**: server không có tool đặt lệnh (đã audit từng `@mcp.tool()`).
2. **Cấu hình**: `broker.json` → `execution.enabled = false`; không có trường
   credential nào tồn tại để điền.
3. **Quyền Claude Code** (`.claude/settings.json`): deny đọc `.env`/khóa/credential,
   deny `curl`/`wget`/`Invoke-WebRequest` (chặn gọi API tùy ý từ shell),
   deny `WebFetch` tới `invest.ocbs.com.vn` (không tương tác broker).
4. **Quy tắc hành vi**: `CLAUDE.md` + `RISK.md` mục 0/7 cấm tuyệt đối việc
   đặt lệnh và xử lý thông tin đăng nhập; risk-manager có quyền phủ quyết.

## Khuyến nghị cho bạn

- Không bao giờ dán mật khẩu/OTP OCB Invest vào chat hay vào tệp trong dự án.
- Chạy `pip install -e tradingview-mcp` từ chính thư mục này (không cài bản
  PyPI để chắc chắn dùng đúng bản đã audit + patch VN).
- Định kỳ `git -C tradingview-mcp log --oneline` để chắc nhánh
  `vietnam-ocbs-extension` không bị thay đổi ngoài ý muốn; mọi diff so với
  upstream xem trong `tradingview-mcp/PATCH_NOTES.md`.
