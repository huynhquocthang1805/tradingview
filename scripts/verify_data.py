# -*- coding: utf-8 -*-
"""verify_data.py — Tự kiểm tra hệ thống trên MÁY CỦA BẠN (5 bài test).

  python scripts/verify_data.py

1. Import gói tradingview-mcp (bản đã patch VN)
2. Validator: hose/hnx/upcom → market "vietnam"
3. Kết nối scanner.tradingview.com (dữ liệu VNINDEX)
4. Phân tích 1 mã thật (HOSE:FPT)
5. Quét setup mẫu (breakout, HOSE, giới hạn 3)

Không đặt lệnh, không cần tài khoản, không cần API key.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tradingview-mcp" / "src"))

PASS, FAIL, WARN = "✅ PASS", "❌ FAIL", "⚠️ WARN"
results: list[tuple[str, str, str]] = []


def check(name: str):
    def deco(fn):
        def run():
            try:
                msg = fn() or ""
                results.append((name, PASS, msg))
            except Exception as exc:  # noqa: BLE001
                results.append((name, FAIL, str(exc)[:140]))
        return run
    return deco


@check("1. Import gói tradingview-mcp")
def t1():
    import tradingview_mcp  # noqa: F401
    from tradingview_mcp.core.services import vietnam_service  # noqa: F401
    return "gói + vietnam_service OK"


@check("2. Validator ánh xạ sàn VN")
def t2():
    from tradingview_mcp.core.utils.validators import get_market_type
    assert get_market_type("hose") == "vietnam"
    assert get_market_type("hnx") == "vietnam"
    assert get_market_type("upcom") == "vietnam"
    return "hose/hnx/upcom → vietnam"


@check("3. Kết nối scanner (VNINDEX)")
def t3():
    from tradingview_ta import TA_Handler, Interval
    h = TA_Handler(symbol="VNINDEX", exchange="HOSE", screener="vietnam",
                   interval=Interval.INTERVAL_1_DAY, timeout=15)
    a = h.get_analysis()
    close = a.indicators.get("close")
    assert close and close > 0
    return f"VNINDEX = {close:,.2f}"


@check("4. Phân tích HOSE:FPT")
def t4():
    from tradingview_mcp.core.services.vietnam_service import vn_analyze_stock
    r = vn_analyze_stock("FPT", "hose", "1D")
    assert not r.get("error"), r.get("error")
    p = r["prediction"]
    return f"FPT {r['analysis']['close']:,.0f} → {p['direction']} ({p['confidence']}%)"


@check("5. Quét breakout HOSE (top 3)")
def t5():
    from tradingview_mcp.core.services.vietnam_service import vn_setup_scan
    r = vn_setup_scan("breakout", "hose", "1D", 3)
    assert not r.get("error"), r.get("error")
    return f"quét {r['universe_scanned']} mã, {len(r['matches'])} kết quả"


def main() -> None:
    print("═══ KIỂM TRA HỆ THỐNG — prediction-only ═══")
    for t in (t1, t2, t3, t4, t5):
        t()
    ok = 0
    for name, status, msg in results:
        print(f"{status}  {name}" + (f" — {msg}" if msg else ""))
        ok += status == PASS
    print(f"─── {ok}/{len(results)} bài đạt ───")
    if ok < len(results):
        print("Gợi ý: (a) pip install -e tradingview-mcp  (b) kiểm tra internet/firewall tới scanner.tradingview.com")
        sys.exit(1)


if __name__ == "__main__":
    main()
