"""Hermetic tests cho engine backtest VN — dữ liệu nến tổng hợp, không mạng."""
from __future__ import annotations

import pytest

from tradingview_mcp.core.services import vn_backtest as bt
from tradingview_mcp.core.services.vn_backtest import (
    MIN_HOLD_SESSIONS, WARMUP, run_backtest, backtest_portfolio,
    _atr, _ema, _rolling_max_prev, sig_breakout, sig_candle, _make_signals,
)


def _c(o, h, l, c, v=1_000_000, d=""):
    return {"date": d, "open": float(o), "high": float(h), "low": float(l),
            "close": float(c), "volume": float(v)}


def _flat_base(n, px=30_000.0, v=1_000_000):
    """n phiên đi ngang quanh px (nền giá) — đủ warmup chỉ báo."""
    out = []
    for i in range(n):
        wiggle = 1 + (0.002 if i % 2 == 0 else -0.002)
        p = px * wiggle
        out.append(_c(p, p * 1.004, p * 0.996, p, v, d=f"D{i:03d}"))
    return out


def _breakout_series(win=True):
    """Nền 70 phiên + phiên breakout khối lượng lớn + diễn biến sau đó."""
    candles = _flat_base(WARMUP + 10)
    base = candles[-1]["close"]
    brk = base * 1.045
    candles.append(_c(base * 1.005, brk * 1.005, base, brk, v=2_600_000, d="BRK"))
    entry_px = brk * 1.005
    candles.append(_c(entry_px, entry_px * 1.01, entry_px * 0.995, entry_px * 1.005, d="ENTRY"))
    if win:
        p = entry_px
        for k in range(8):  # tăng dần vượt mục tiêu 2×ATR
            p *= 1.025
            candles.append(_c(p / 1.02, p * 1.005, p / 1.03, p, d=f"UP{k}"))
    else:
        p = entry_px
        for k in range(8):
            p *= 0.965
            candles.append(_c(p * 1.01, p * 1.015, p * 0.99, p, d=f"DN{k}"))
    return candles


class TestIndicators:
    def test_ema_sma_shapes(self):
        vals = [float(i) for i in range(1, 61)]
        e = _ema(vals, 20)
        assert e[18] is None and e[19] is not None
        assert e[-1] > e[19]

    def test_atr_positive(self):
        candles = _flat_base(40)
        a = _atr(candles, 14)
        assert a[12] is None and a[14] is not None and a[-1] > 0

    def test_rolling_max_prev_excludes_current(self):
        vals = [1, 2, 3, 100, 4]
        m = _rolling_max_prev(vals, 3)
        assert m[3] == 3      # không gồm chính nó
        assert m[4] == 100


class TestSignals:
    def test_breakout_signal_fires_on_engineered_bar(self):
        candles = _breakout_series()
        ctx = _make_signals(candles)
        i_brk = next(i for i, c in enumerate(candles) if c["date"] == "BRK")
        assert sig_breakout(candles, i_brk, ctx) is True
        assert sig_breakout(candles, i_brk - 1, ctx) is False

    def test_candle_signal_hammer_after_3_red(self):
        candles = _flat_base(WARMUP)
        px = candles[-1]["close"]
        for k in range(3):  # 3 phiên giảm về EMA20
            px *= 0.985
            candles.append(_c(px * 1.012, px * 1.014, px * 0.998, px, d=f"R{k}"))
        # búa: bóng dưới sâu, đóng cửa xanh
        candles.append(_c(px * 0.998, px * 1.006, px * 0.94, px * 1.004, v=1_400_000, d="HAM"))
        ctx = _make_signals(candles)
        assert sig_candle(candles, len(candles) - 1, ctx) is True


class TestEngineVNRealism:
    def test_winning_breakout_hits_target_with_costs(self):
        r = run_backtest(_breakout_series(win=True), "breakout", symbol="TEST")
        assert not r.get("error")
        m = r["metrics"]
        assert m["trades"] == 1
        t = r["trades_tail"][0]
        assert t["reason"] in ("target", "time_stop", "end_of_data")
        assert t["qty"] % 100 == 0 and t["qty"] > 0
        if t["reason"] == "target":
            assert t["pnl_vnd"] > 0
            # phí+thuế phải làm PnL nhỏ hơn chênh lệch giá thô
            gross = (t["exit"] - t["entry"]) * t["qty"]
            assert t["pnl_vnd"] < gross

    def test_tplus_blocks_early_exit(self):
        """Stop chạm ngay phiên T+1 → chỉ được thoát từ phiên thứ 2 sau mua."""
        candles = _flat_base(WARMUP + 10)
        base = candles[-1]["close"]
        brk = base * 1.045
        candles.append(_c(base, brk * 1.005, base, brk, v=2_600_000, d="BRK"))
        e = brk * 1.005
        candles.append(_c(e, e * 1.005, e * 0.99, e, d="ENTRY"))
        crash1 = e * 0.90   # T+1: thủng stop nhưng CHƯA nằm sàn (-7% từ e*1.0 prev close ~ e)
        candles.append(_c(e * 0.97, e * 0.97, crash1 * 0.995, crash1 * 1.02, d="T1"))
        candles.append(_c(crash1, crash1 * 1.01, crash1 * 0.97, crash1, d="T2"))
        candles.append(_c(crash1, crash1 * 1.02, crash1 * 0.99, crash1 * 1.01, d="T3"))
        r = run_backtest(candles, "breakout", symbol="TPLUS")
        t = r["trades_tail"][0]
        assert t["reason"] == "tplus_stop"
        assert t["held_sessions"] >= MIN_HOLD_SESSIONS
        assert t["pnl_vnd"] < 0

    def test_floor_lock_delays_stop_and_worsens_loss(self):
        """Nằm sàn liên tiếp: stop không khớp, thoát trễ với giá tệ hơn stop."""
        candles = _flat_base(WARMUP + 10)
        base = candles[-1]["close"]
        brk = base * 1.045
        candles.append(_c(base, brk * 1.005, base, brk, v=2_600_000, d="BRK"))
        e = brk * 1.005
        candles.append(_c(e, e * 1.005, e * 0.99, e, d="ENTRY"))
        p = e
        p1 = p * 0.9302  # T+1 giảm sàn (~-7%): khóa T+ và nằm sàn
        candles.append(_c(p * 0.97, p * 0.97, p1, p1, d="F1"))
        p2 = p1 * 0.9302  # T+2 tiếp tục nằm sàn → stop vẫn không khớp
        candles.append(_c(p1 * 0.99, p1 * 0.99, p2, p2, d="F2"))
        p3o = p2 * 0.97   # T+3 mở thấp nhưng thoát được (không đóng sàn)
        candles.append(_c(p3o, p3o * 1.03, p3o * 0.99, p3o * 1.02, d="F3"))
        candles.append(_c(p3o, p3o * 1.01, p3o * 0.98, p3o, d="F4"))
        r = run_backtest(candles, "breakout", symbol="FLOOR")
        m, t = r["metrics"], r["trades_tail"][0]
        assert m["floor_locked_events"] >= 1
        assert t["reason"] == "floor_delayed_stop"
        assert t["exit"] < t["stop"]  # trượt giá thật: thoát DƯỚI mức stop lý thuyết
        assert t["pnl_vnd"] < 0

    def test_gap_chase_filter_skips_entry(self):
        """Mở cửa gap +5% so với giá tín hiệu → kỷ luật không mua đuổi."""
        candles = _flat_base(WARMUP + 10)
        base = candles[-1]["close"]
        brk = base * 1.045
        candles.append(_c(base, brk * 1.005, base, brk, v=2_600_000, d="BRK"))
        gap = brk * 1.05
        candles.append(_c(gap, gap * 1.01, gap * 0.99, gap, d="GAP"))
        for _ in range(4):
            candles.append(_c(gap, gap * 1.005, gap * 0.995, gap, d="X"))
        r = run_backtest(candles, "breakout", symbol="GAP")
        assert r["metrics"]["trades"] == 0

    def test_errors(self):
        assert "error" in run_backtest(_flat_base(30), "breakout")
        assert "error" in run_backtest(_breakout_series(), "moon")


class TestPortfolio:
    def test_portfolio_aggregates(self, monkeypatch):
        monkeypatch.setattr(bt, "load_history",
                            lambda sym, **k: _breakout_series(win=(sym == "WIN")))
        out = backtest_portfolio(["WIN", "LOSE"], strategy="breakout")
        assert out["symbols_tested"] == 2
        assert out["aggregate"]["trades"] >= 2
        assert out["aggregate"]["best"] == "WIN"
        assert out["mode"] == "research_only"

    def test_portfolio_no_data_hint(self, monkeypatch):
        monkeypatch.setattr(bt, "load_history", lambda sym, **k: [])
        out = backtest_portfolio(["AAA"])
        assert "error" in out and "vnstock" in out["hint"]

    def test_csv_loader(self, tmp_path):
        f = tmp_path / "FPT.csv"
        f.write_text("date,open,high,low,close,volume\n"
                     "2024-01-02,100,110,95,105,1000\n"
                     "2024-01-03,105,112,101,110,1200\n", encoding="utf-8")
        rows = bt.load_history_csv("HOSE:FPT", str(tmp_path))
        assert len(rows) == 2 and rows[1]["close"] == 110.0
