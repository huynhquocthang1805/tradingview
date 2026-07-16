# -*- coding: utf-8 -*-
"""update_symbols.py — Tự cập nhật danh sách mã 3 sàn VN từ TradingView scanner.

Chạy trên máy của bạn (cần internet tới scanner.tradingview.com):
  python scripts/update_symbols.py            # xem trước
  python scripts/update_symbols.py --write    # ghi đè coinlist/hose|hnx|upcom.txt

Lọc theo giá trị giao dịch trung bình để giữ universe thanh khoản
(mặc định: HOSE/HNX ≥ 3 tỷ VND/phiên, UPCOM ≥ 1 tỷ).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tradingview-mcp" / "src"))

MIN_AVG_VALUE_VND = {"HOSE": 3e9, "HNX": 3e9, "UPCOM": 1e9}


def fetch(exchange: str) -> list[str]:
    from tradingview_screener import Query
    from tradingview_screener.column import Column

    q = (
        Query()
        .set_markets("vietnam")
        .select("name", "close", "average_volume_30d_calc", "type")
        .where(
            Column("exchange") == exchange,
            Column("type") == "stock",
        )
        .order_by("Value.Traded", ascending=False)
        .limit(600)
    )
    _, df = q.get_scanner_data()
    if df is None or df.empty:
        return []
    out: list[str] = []
    thresh = MIN_AVG_VALUE_VND[exchange]
    for _, row in df.iterrows():
        ticker = row.get("ticker")  # dạng "HOSE:FPT"
        close = row.get("close") or 0
        avg_vol = row.get("average_volume_30d_calc") or 0
        if not ticker:
            continue
        if close * avg_vol >= thresh:
            out.append(str(ticker))
    return sorted(set(out))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="ghi đè coinlist/*.txt")
    a = ap.parse_args()

    try:
        import tradingview_screener  # noqa: F401
    except ImportError:
        print("❌ Thiếu thư viện. Chạy một lần: pip install -e tradingview-mcp")
        sys.exit(1)

    coinlist = ROOT / "tradingview-mcp" / "src" / "tradingview_mcp" / "coinlist"
    for ex, fname in (("HOSE", "hose.txt"), ("HNX", "hnx.txt"), ("UPCOM", "upcom.txt")):
        try:
            syms = fetch(ex)
        except Exception as exc:  # noqa: BLE001
            print(f"❌ {ex}: lỗi tải ({exc})")
            continue
        print(f"{ex}: {len(syms)} mã đạt chuẩn thanh khoản")
        if a.write and syms:
            (coinlist / fname).write_text("\n".join(syms) + "\n", encoding="utf-8")
            print(f"   → đã ghi {coinlist / fname}")
    if not a.write:
        print("(chạy lại với --write để ghi đè danh sách)")


if __name__ == "__main__":
    main()
