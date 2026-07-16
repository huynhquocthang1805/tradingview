# -*- coding: utf-8 -*-
"""daily_report.py — Báo cáo tự động sau phiên (chạy bằng Task Scheduler 15:10).

Tạo data/reports/YYYY-MM-DD.md: chế độ thị trường, chỉ số, gợi ý tổng hợp,
mô hình nến nổi bật, trạng thái watchlist + dự đoán mở. Đồng thời cập nhật
data/state/latest.json (statusline dùng). CHỈ DỰ ĐOÁN — không đặt lệnh.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import (  # noqa: E402
    DATA, fmt_num, load_watchlist, now_vn, open_predictions, save_json,
    session_phase, try_import_mcp, STATE_DIR,
)

REPORTS = DATA / "reports"


def main() -> None:
    vs = try_import_mcp()
    ts = now_vn()
    lines = [f"# Báo cáo sau phiên — {ts.strftime('%d/%m/%Y %H:%M')} ICT",
             f"_{session_phase()['label']}_", ""]

    if vs is None:
        lines += ["⚠️ Chưa cài gói dữ liệu (`pip install -e tradingview-mcp`) — "
                  "báo cáo chỉ gồm phần cục bộ.", ""]
        overview = suggest = candles = None
    else:
        try:
            overview = vs.vn_market_overview("1D", limit=5)
        except Exception:
            overview = None
        try:
            suggest = vs.vn_suggest_stocks("hose", limit=5)
        except Exception:
            suggest = None
        try:
            candles = vs.vn_candle_scan("hose", "1D", limit=8)
        except Exception:
            candles = None

    # ── Thị trường ──
    if overview and not overview.get("error"):
        lines.append("## Thị trường")
        for sym, s in overview.get("indices", {}).items():
            lines.append(f"- **{sym.split(':')[-1]}**: {fmt_num(s.get('close'))} "
                         f"({fmt_num(s.get('change_pct'), 2)}%) — "
                         f"{s.get('recommendation_vi') or ''}")
        b = overview.get("breadth", {})
        lines.append(f"- Breadth HOSE: {b.get('advancers')}↑ / {b.get('decliners')}↓ "
                     f"/ {b.get('unchanged')}=")
        lines.append("")
        state = {"date": ts.strftime("%Y-%m-%d"),
                 "saved_at": ts.isoformat(timespec="seconds"),
                 "indices": overview.get("indices", {}),
                 "breadth": b, "risk_status": "OK",
                 "open_predictions": len(open_predictions()),
                 "mode": "prediction_only"}
        save_json(STATE_DIR / "latest.json", state)

    # ── Gợi ý tổng hợp ──
    if suggest and not suggest.get("error") and suggest.get("suggestions"):
        rg = suggest.get("regime", {})
        lines.append(f"## Gợi ý tổng hợp {rg.get('flag', '')} ({rg.get('label', '')})")
        for s in suggest.get("suggestions", []):
            lines.append(f"- **{s['symbol'].split(':')[-1]}** — {s['composite_score']}/100 "
                         f"(setup {s['score_breakdown']['setup_ky_thuat']} · "
                         f"nến {s['score_breakdown']['mo_hinh_nen']} · "
                         f"cơ bản {s['score_breakdown']['co_ban']}) — "
                         f"{', '.join(s['candle_patterns'][:2])}")
        lines.append("")
        lines.append("> Tin tức CHƯA kiểm tra tự động — mở Claude và chạy `/goi-y` "
                     "để có lớp tin tức + thẩm định rủi ro đầy đủ.")
        lines.append("")

    # ── Nến nổi bật ──
    if candles and not candles.get("error") and candles.get("matches"):
        lines.append("## Mô hình nến nổi bật (HOSE)")
        for m in candles["matches"][:8]:
            lines.append(f"- {m['symbol'].split(':')[-1]}: {', '.join(m['patterns'][:3])} "
                         f"→ {m['bias']} ({fmt_num(m.get('change_pct'), 1)}%)")
        lines.append("")

    # ── Watchlist & nhật ký ──
    wl = load_watchlist()
    lines.append("## Theo dõi")
    lines.append(f"- Watchlist: {', '.join(wl.get('stocks', [])) or '(trống)'}")
    preds = open_predictions()
    if preds:
        lines.append(f"- Dự đoán đang mở ({len(preds)}):")
        for e in preds[:10]:
            lines.append(f"  - {e.get('symbol')}: {e.get('direction')} "
                         f"(stop {e.get('stop', '—')}, tin cậy {e.get('confidence', '—')}%)")
    else:
        lines.append("- Không có dự đoán mở.")
    lines += ["", "---",
              "_Báo cáo tự động, chỉ mang tính dự đoán/nghiên cứu — không phải "
              "khuyến nghị đầu tư. Lệnh do bạn tự đặt trên OCB Invest._"]

    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{ts.strftime('%Y-%m-%d')}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[daily_report] Đã ghi {out}")


if __name__ == "__main__":
    main()
