"""Hermetic tests cho từ điển mô hình nến đa-nến + thống kê dự báo."""
from __future__ import annotations

from tradingview_mcp.core.services import vn_candle_patterns as cp


def _c(o, h, l, cl, d=""):
    return {"date": d, "open": float(o), "high": float(h), "low": float(l),
            "close": float(cl), "volume": 1_000_000.0}


def _down_ctx(n=6, px=100.0):
    """n nến giảm dần làm bối cảnh downtrend."""
    out = []
    for i in range(n):
        out.append(_c(px, px * 1.004, px * 0.985, px * 0.99, d=f"D{i}"))
        px *= 0.99
    return out, px


def _up_ctx(n=6, px=100.0):
    out = []
    for i in range(n):
        out.append(_c(px, px * 1.015, px * 0.996, px * 1.01, d=f"U{i}"))
        px *= 1.01
    return out, px


class TestSingleBar:
    def test_hammer_needs_downtrend(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.004, px * 0.90, px * 1.002, d="HAM"))  # bóng dưới sâu
        assert "hammer" in cp.detect_at(cs, len(cs) - 1)
        # cùng nến trong uptrend → không phải hammer (là hanging man)
        cs2, px2 = _up_ctx()
        cs2.append(_c(px2, px2 * 1.004, px2 * 0.90, px2 * 1.002, d="HM"))
        hits = cp.detect_at(cs2, len(cs2) - 1)
        assert "hammer" not in hits and "hanging_man" in hits

    def test_shooting_star_uptrend(self):
        cs, px = _up_ctx()
        cs.append(_c(px, px * 1.10, px * 0.998, px * 1.005, d="SS"))
        assert "shooting_star" in cp.detect_at(cs, len(cs) - 1)

    def test_doji_variants_swallow_generic(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.001, px * 0.93, px * 1.0005, d="DD"))  # dragonfly
        hits = cp.detect_at(cs, len(cs) - 1)
        assert "dragonfly_doji" in hits and "doji" not in hits

    def test_marubozu(self):
        cs, _ = _up_ctx()
        cs.append(_c(100, 105.2, 99.9, 105, d="MB"))
        assert "marubozu_bull" in cp.detect_at(cs, len(cs) - 1)


class TestTwoBar:
    def test_bullish_engulfing(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.002, px * 0.97, px * 0.975, d="RED"))
        cs.append(_c(px * 0.97, px * 1.01, px * 0.965, px * 1.005, d="ENG"))
        assert "bullish_engulfing" in cp.detect_at(cs, len(cs) - 1)

    def test_piercing_line_vs_engulfing_boundary(self):
        cs, px = _down_ctx()
        # nến đen dài
        cs.append(_c(px, px * 1.002, px * 0.94, px * 0.945, d="BLK"))
        blk = cs[-1]
        mid = (blk["open"] + blk["close"]) / 2
        # mở dưới close nến đen, đóng trên trung điểm nhưng dưới open nến đen
        cs.append(_c(blk["close"] * 0.99, mid * 1.02, blk["close"] * 0.985, mid * 1.01, d="PRC"))
        hits = cp.detect_at(cs, len(cs) - 1)
        assert "piercing_line" in hits and "bullish_engulfing" not in hits

    def test_dark_cloud_cover(self):
        cs, px = _up_ctx()
        cs.append(_c(px, px * 1.06, px * 0.998, px * 1.055, d="WHT"))
        wht = cs[-1]
        mid = (wht["open"] + wht["close"]) / 2
        cs.append(_c(wht["close"] * 1.01, wht["close"] * 1.015, mid * 0.99, mid * 0.995, d="DCC"))
        assert "dark_cloud_cover" in cp.detect_at(cs, len(cs) - 1)

    def test_harami_and_cross(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.002, px * 0.93, px * 0.935, d="BIG"))
        big = cs[-1]
        lo, hi = big["close"], big["open"]
        m = (lo + hi) / 2
        cs.append(_c(m * 0.998, m * 1.01, m * 0.99, m * 1.004, d="HAR"))
        assert "harami_bull" in cp.detect_at(cs, len(cs) - 1)
        cs[-1] = _c(m, m * 1.01, m * 0.99, m * 1.0003, d="HCX")  # doji trong thân
        hits = cp.detect_at(cs, len(cs) - 1)
        assert "harami_cross_bull" in hits


class TestThreeFiveBar:
    def test_morning_star_and_doji_variant(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.002, px * 0.93, px * 0.935, d="A"))     # đen dài
        a = cs[-1]
        cs.append(_c(a["close"] * 0.99, a["close"] * 1.0, a["close"] * 0.975, a["close"] * 0.9905, d="B"))  # thân nhỏ
        mid_a = (a["open"] + a["close"]) / 2
        cs.append(_c(a["close"], mid_a * 1.03, a["close"] * 0.99, mid_a * 1.02, d="C"))  # trắng vượt trung điểm
        hits = cp.detect_at(cs, len(cs) - 1)
        assert "morning_star" in hits

    def test_three_white_soldiers(self):
        cs, px = _down_ctx()
        p = px
        for k in range(3):
            cs.append(_c(p, p * 1.035, p * 0.998, p * 1.033, d=f"S{k}"))
            p *= 1.03
        assert "three_white_soldiers" in cp.detect_at(cs, len(cs) - 1)

    def test_rising_three_methods(self):
        cs, px = _up_ctx()
        cs.append(_c(px, px * 1.05, px * 0.999, px * 1.048, d="BIGW"))   # trắng dài
        big = cs[-1]
        m = big["close"] * 0.99
        for k in range(3):                                               # 3 nến nhỏ trong biên
            cs.append(_c(m, m * 1.008, m * 0.985, m * 0.995, d=f"m{k}"))
            m *= 0.995
        cs.append(_c(m, big["close"] * 1.03, m * 0.998, big["close"] * 1.025, d="BRK"))
        assert "rising_three_methods" in cp.detect_at(cs, len(cs) - 1)

    def test_stick_sandwich(self):
        cs, px = _down_ctx()
        cs.append(_c(px, px * 1.002, px * 0.96, px * 0.965, d="B1"))
        b1 = cs[-1]
        cs.append(_c(b1["close"] * 1.001, b1["close"] * 1.03, b1["close"], b1["close"] * 1.025, d="W"))
        cs.append(_c(b1["close"] * 1.03, b1["close"] * 1.035, b1["close"] * 0.999, b1["close"] * 1.001, d="B2"))
        assert "stick_sandwich" in cp.detect_at(cs, len(cs) - 1)


class TestForwardStats:
    def _series_with_pattern_then_rally(self):
        cs, px = _down_ctx(8)
        cs.append(_c(px, px * 1.002, px * 0.97, px * 0.975, d="RED"))
        cs.append(_c(px * 0.97, px * 1.01, px * 0.965, px * 1.005, d="ENG"))  # bullish engulfing
        p = cs[-1]["close"]
        for k in range(12):
            p *= 1.01
            cs.append(_c(p / 1.01, p * 1.004, p / 1.015, p, d=f"R{k}"))
        return cs

    def test_stats_hit_rate_for_engineered_rally(self):
        cs = self._series_with_pattern_then_rally()
        stats = cp.pattern_forward_stats(cs, horizons=(3, 5), warmup=6)
        eng = stats.get("bullish_engulfing")
        assert eng and eng["count"] >= 1
        assert eng["forward"]["3p"]["hit_rate_pct"] == 100.0
        assert eng["forward"]["3p"]["avg_ret_pct"] > 0
        assert eng["reliability"].startswith("mẫu nhỏ")

    def test_analyze_symbol_active_patterns(self):
        cs, px = _down_ctx(35)
        cs.append(_c(px, px * 1.004, px * 0.90, px * 1.002, d="HAM"))  # hammer ở nến cuối
        out = cp.analyze_symbol_patterns(cs, horizons=(3,))
        keys = [a["pattern"] for a in out["active_on_last_bar"]]
        assert "hammer" in keys
        assert out["mode"] == "research_only"

    def test_short_history_error(self):
        cs, _ = _down_ctx(5)
        assert "error" in cp.analyze_symbol_patterns(cs)
