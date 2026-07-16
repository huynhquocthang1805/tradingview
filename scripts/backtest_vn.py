# -*- coding: utf-8 -*-
"""backtest_vn.py — Kiểm chứng thuật toán trên dữ liệu lịch sử chứng khoán VN.

  python scripts/backtest_vn.py --strategy breakout --symbols FPT,HPG,SSI
  python scripts/backtest_vn.py --strategy candle --symbols watchlist --start 2021-01-01
  python scripts/backtest_vn.py --strategy pullback --symbols FPT --source csv

Nguồn dữ liệu: vnstock (pip install vnstock) hoặc CSV data/history/<MÃ>.csv.
CHỈ NGHIÊN CỨU — mô phỏng quá khứ, không đặt lệnh, không bảo đảm tương lai.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import MCP_SRC, load_watchlist, now_vn  # noqa: E402

sys.path.insert(0, str(MCP_SRC))


def main() -> None:
    ap = argparse.ArgumentParser(description="Backtest chuẩn thị trường VN (research-only)")
    ap.add_argument("--strategy", default="breakout", choices=["breakout", "pullback", "candle"])
    ap.add_argument("--symbols", default="watchlist",
                    help="Danh sách mã cách nhau dấu phẩy, hoặc 'watchlist'")
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--exchange", default="hose", choices=["hose", "hnx", "upcom"])
    ap.add_argument("--source", default="auto", choices=["auto", "vnstock", "csv"])
    ap.add_argument("--capital", type=float, default=100_000_000)
    ap.add_argument("--risk", type=float, default=1.0)
    a = ap.parse_args()

    try:
        from tradingview_mcp.core.services.vn_backtest import backtest_portfolio
    except ImportError as exc:
        print(f"❌ Chưa cài gói dữ liệu ({exc}). Chạy một lần: pip install -e tradingview-mcp")
        sys.exit(1)

    if a.symbols.strip().lower() == "watchlist":
        wl = load_watchlist()
        symbols = [s.split(":")[-1] for s in wl.get("stocks", [])]
    else:
        symbols = [s.strip() for s in a.symbols.split(",") if s.strip()]
    if not symbols:
        print("❌ Không có mã nào để backtest.")
        sys.exit(1)

    print(f"🔬 Backtest {a.strategy} | {len(symbols)} mã | từ {a.start} | "
          f"vốn {a.capital:,.0f} VND, rủi ro {a.risk}%/lệnh")
    out = backtest_portfolio(symbols, strategy=a.strategy, start=a.start,
                             exchange=a.exchange, source=a.source,
                             capital_vnd=a.capital, risk_pct=a.risk)
    if out.get("error"):
        print(f"❌ {out['error']}")
        print(f"   → {out.get('hint', '')}")
        sys.exit(1)

    ag = out["aggregate"]
    print("─" * 62)
    print(f"Tổng lệnh: {ag['trades']} | Win rate TB: {ag['avg_win_rate_pct']}% | "
          f"Kỳ vọng TB: {ag['avg_expectancy_r']}R")
    print(f"PnL tổng: {ag['total_pnl_vnd']:,.0f} VND | Nằm sàn kẹt stop: "
          f"{ag['floor_locked_events']} lần | Tốt nhất: {ag['best']} | Tệ nhất: {ag['worst']}")
    print("─" * 62)
    print(f"{'Mã':<8}{'Lệnh':>5}{'Win%':>7}{'PnL(tr)':>10}{'E(R)':>7}{'MaxDD%':>8}{'KẹtSàn':>8}")
    for r in out["per_symbol"]:
        pnl_tr = (r["total_pnl_vnd"] or 0) / 1e6
        print(f"{r['symbol']:<8}{r['trades']:>5}{str(r['win_rate_pct']):>7}"
              f"{pnl_tr:>10.1f}{str(r['expectancy_r']):>7}"
              f"{str(r['max_drawdown_pct']):>8}{r['floor_locked_events']:>8}")
    if out.get("skipped"):
        print("Bỏ qua (thiếu dữ liệu):", ", ".join(s["symbol"] for s in out["skipped"]))
    print("⚠️ Kết quả quá khứ không bảo đảm tương lai — dùng để hiệu chỉnh quy tắc, "
          "không phải lời hứa lợi nhuận.")


if __name__ == "__main__":
    main()
