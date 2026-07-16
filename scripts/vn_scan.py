# -*- coding: utf-8 -*-
"""vn_scan.py — Quét thị trường VN cho hooks và lệnh /scan.

  python scripts/vn_scan.py --premarket           # bối cảnh đầu phiên (hook)
  python scripts/vn_scan.py --setup breakout      # quét setup (breakout|pullback|volume)
  python scripts/vn_scan.py --watchlist           # phân tích nhanh watchlist

Tự hạ cấp khi offline/thiếu thư viện: phần stdlib (lịch phiên, watchlist,
trạng thái EOD, nhật ký) luôn chạy; phần dữ liệu trực tuyến báo rõ lý do bỏ qua.
CHỈ DỰ ĐOÁN — không có bất kỳ chức năng đặt lệnh nào.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import (  # noqa: E402
    STATE_DIR, fmt_num, load_json, load_watchlist, now_vn,
    open_predictions, session_phase, try_import_mcp,
)


def print_premarket() -> None:
    ph = session_phase()
    wl = load_watchlist()
    print(f"⏰ {ph['time']} — {ph['label']}")
    print(f"📋 Watchlist: {', '.join(wl.get('stocks', [])) or '(trống — sửa data/watchlist.json)'}")

    preds = open_predictions()
    if preds:
        print(f"🔎 Dự đoán đang mở ({len(preds)}):")
        for e in preds[:8]:
            print(f"   • {e.get('symbol')}: {e.get('direction')} (tin cậy {e.get('confidence','—')}%, "
                  f"stop {e.get('stop','—')}) — {e.get('ts','')[:10]}")
    else:
        print("🔎 Chưa có dự đoán mở.")

    state = load_json(STATE_DIR / "latest.json", {})
    if state.get("date"):
        idx = state.get("indices", {})
        vni = idx.get("HOSE:VNINDEX") or {}
        if vni.get("close"):
            print(f"🗂 Trạng thái EOD gần nhất ({state['date']}): "
                  f"VNINDEX {fmt_num(vni.get('close'))} ({fmt_num(vni.get('change_pct'), 2)}%), "
                  f"breadth {state.get('breadth', {}).get('advancers', '—')}↑/"
                  f"{state.get('breadth', {}).get('decliners', '—')}↓")

    vs = try_import_mcp()
    if vs is None:
        print("ℹ️ Bối cảnh trực tuyến: bỏ qua (chưa cài gói tradingview-mcp cho Python này).")
        print("   → Dùng MCP tool `vn_market_overview` trong phiên Claude, hoặc `pip install -e tradingview-mcp`.")
        return
    try:
        ov = vs.vn_market_overview("1D", limit=5)
        if ov.get("error"):
            raise RuntimeError(ov["error"])
    except Exception as exc:  # noqa: BLE001
        print(f"ℹ️ Bối cảnh trực tuyến: không lấy được ({exc}). Dùng MCP tool khi cần.")
        return
    print("📈 Chỉ số:")
    for sym, s in ov.get("indices", {}).items():
        print(f"   • {sym}: {fmt_num(s.get('close'))} ({fmt_num(s.get('change_pct'),2)}%) "
              f"RSI {fmt_num(s.get('RSI'),0)} — {s.get('recommendation_vi') or s.get('recommendation','')}")
    b = ov.get("breadth", {})
    print(f"   Breadth HOSE: {b.get('advancers')}↑ / {b.get('decliners')}↓ / {b.get('unchanged')}=")
    tg = ov.get("top_gainers", [])[:5]
    if tg:
        print("   Top tăng:", ", ".join(f"{r['symbol'].split(':')[-1]} +{fmt_num(r.get('change_pct'),1)}%" for r in tg))


def print_setup_scan(setup: str, exchange: str, limit: int) -> None:
    vs = try_import_mcp()
    if vs is None:
        print("❌ Cần gói dữ liệu: chạy `pip install -e tradingview-mcp` (một lần), "
              "hoặc dùng MCP tool `vn_setup_scan` ngay trong Claude.")
        return
    res = vs.vn_setup_scan(setup, exchange, "1D", limit)
    if res.get("error"):
        print(f"❌ {res['error']}")
        if "not installed" in str(res["error"]):
            print("   → Chạy một lần: pip install -e tradingview-mcp  (hoặc dùng MCP tool vn_setup_scan trong Claude)")
        return
    print(f"🔍 Quét {res['setup']} — {res['exchange']} ({res['universe_scanned']} mã) — {res['session']['label']}")
    if not res["matches"]:
        print("   Không có mã đạt ngưỡng hôm nay.")
        return
    for i, r in enumerate(res["matches"], 1):
        sym = r["symbol"].split(":")[-1]
        print(f" {i:>2}. {sym:<6} {r['flag']} — điểm {r['score']} | giá {fmt_num(r['close'])} "
              f"({fmt_num(r['change_pct'],1)}%) RSI {fmt_num(r['RSI'],0)}")
        print(f"     ↳ {'; '.join(r['criteria'])}")
    print("⚠️ Đây là dự đoán/xếp hạng kỹ thuật, không phải khuyến nghị. Đối chiếu RISK.md trước khi hành động.")


def print_watchlist() -> None:
    vs = try_import_mcp()
    wl = load_watchlist()
    stocks = wl.get("stocks", [])
    if not stocks:
        print("(watchlist trống — sửa data/watchlist.json)")
        return
    if vs is None:
        print("❌ Cần gói dữ liệu (pip install -e tradingview-mcp) hoặc dùng MCP tool vn_stock_analysis.")
        return
    for s in stocks[:15]:
        ex = "hose"
        if ":" in s:
            ex, s = s.split(":", 1)
            ex = ex.lower()
        try:
            r = vs.vn_analyze_stock(s, ex, "1D")
            if r.get("error"):
                print(f" • {s.upper():<6} — lỗi: {r['error']}")
                continue
            a, p = r["analysis"], r["prediction"]
            print(f" • {s.upper():<6} {fmt_num(a.get('close')):>10} ({fmt_num(a.get('change_pct'),1)}%) "
                  f"RSI {fmt_num(a.get('RSI'),0)} → {p['direction']} (tin cậy {p['confidence']}%)")
        except Exception as exc:  # noqa: BLE001
            print(f" • {s.upper():<6} — không lấy được dữ liệu ({exc})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Quét thị trường VN (prediction-only)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--premarket", action="store_true")
    g.add_argument("--setup", choices=["breakout", "pullback", "volume"])
    g.add_argument("--watchlist", action="store_true")
    ap.add_argument("--exchange", default="hose", choices=["hose", "hnx", "upcom"])
    ap.add_argument("--limit", type=int, default=10)
    a = ap.parse_args()

    if a.premarket:
        print_premarket()
    elif a.setup:
        print_setup_scan(a.setup, a.exchange, a.limit)
    else:
        print_watchlist()


if __name__ == "__main__":
    main()
