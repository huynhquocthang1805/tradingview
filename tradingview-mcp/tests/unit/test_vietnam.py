"""Hermetic tests for the Vietnam (HOSE/HNX/UPCOM) extension.

No network: upstream analysis is monkeypatched, matching the conventions of
the rest of the unit suite.
"""
from __future__ import annotations

from datetime import datetime

import pytest

from tradingview_mcp.core.utils.validators import (
    EXCHANGE_SCREENER,
    STOCK_EXCHANGES,
    get_market_type,
    get_tv_exchange_prefix,
    is_stock_exchange,
    normalize_tradingview_symbol,
    sanitize_exchange,
)
from tradingview_mcp.core.services import vietnam_service as vn
from tradingview_mcp.core.services.vietnam_service import (
    TZ_VN,
    band_limits,
    price_step,
    round_to_tick,
    session_phase,
)


# ─── Validator wiring ─────────────────────────────────────────────────────────

class TestVietnamValidators:
    def test_exchanges_map_to_vietnam_screener(self):
        for ex in ("hose", "hnx", "upcom", "vn"):
            assert EXCHANGE_SCREENER[ex] == "vietnam"
            assert get_market_type(ex) == "vietnam"

    def test_vn_exchanges_are_stock_markets(self):
        for ex in ("hose", "hnx", "upcom", "vn"):
            assert ex in STOCK_EXCHANGES
            assert is_stock_exchange(ex)

    def test_sanitize_exchange_accepts_vn_boards(self):
        assert sanitize_exchange("HOSE") == "hose"
        assert sanitize_exchange("hnx") == "hnx"
        assert sanitize_exchange("Upcom") == "upcom"

    def test_tv_prefixes(self):
        assert get_tv_exchange_prefix("hose") == "HOSE"
        assert get_tv_exchange_prefix("hnx") == "HNX"
        assert get_tv_exchange_prefix("upcom") == "UPCOM"
        assert get_tv_exchange_prefix("vn") == "HOSE"

    def test_symbol_normalization(self):
        assert normalize_tradingview_symbol("fpt", "hose") == "HOSE:FPT"
        assert normalize_tradingview_symbol("SHS", "hnx") == "HNX:SHS"
        assert normalize_tradingview_symbol("acv", "upcom") == "UPCOM:ACV"
        # index aliases resolve regardless of exchange argument
        assert normalize_tradingview_symbol("VNINDEX", "hose") == "HOSE:VNINDEX"
        assert normalize_tradingview_symbol("vn30", "vn") == "HOSE:VN30"
        assert normalize_tradingview_symbol("HNXINDEX", "hnx") == "HNX:HNXINDEX"

    def test_gold_alias_not_applied_on_vn_stock_exchange(self):
        # NYSE:GOLD-style collision guard extends to VN boards
        assert normalize_tradingview_symbol("GOLD", "hose") == "HOSE:GOLD"


# ─── Microstructure math ──────────────────────────────────────────────────────

class TestTickAndBands:
    def test_hose_tick_bands(self):
        assert price_step("hose", 9_990) == 10
        assert price_step("hose", 10_000) == 50
        assert price_step("hose", 49_950) == 50
        assert price_step("hose", 50_000) == 100
        assert price_step("hose", 120_000) == 100

    def test_hnx_upcom_flat_tick(self):
        assert price_step("hnx", 12_345) == 100
        assert price_step("upcom", 8_000) == 100

    def test_round_to_tick_directions(self):
        assert round_to_tick(25_549, "hose", "down") == 25_500
        assert round_to_tick(25_501, "hose", "up") == 25_550
        assert round_to_tick(25_525, "hose") == 25_500  # nearest, banker's-free

    def test_band_limits_hose(self):
        b = band_limits("hose", 30_000)
        # +7% = 32,100 (already on tick), -7% = 27,900 (on tick)
        assert b["ceiling"] == 32_100
        assert b["floor"] == 27_900
        assert b["band_pct"] == 7.0

    def test_band_limits_round_inside_band(self):
        b = band_limits("hose", 30_050)
        # raw ceiling 32,153.5 → down to 32,150; raw floor 27,946.5 → up to 27,950
        assert b["ceiling"] == 32_150
        assert b["floor"] == 27_950

    def test_band_limits_upcom_wider(self):
        b = band_limits("upcom", 10_000)
        assert b["ceiling"] == 11_500  # +15%
        assert b["floor"] == 8_500     # -15%
        assert b["band_pct"] == 15.0

    def test_band_limits_bad_input(self):
        assert band_limits("hose", 0) == {"ceiling": None, "floor": None, "band_pct": None}
        assert band_limits("nasdaq", 100)["ceiling"] is None


# ─── Session clock ────────────────────────────────────────────────────────────

class TestSessionPhase:
    def _at(self, h, m, weekday=2):  # default Wednesday
        # 2026-07-08 is a Wednesday
        base = datetime(2026, 7, 6, tzinfo=TZ_VN)  # Monday
        d = base.replace(hour=h, minute=m)
        return d.replace(day=6 + weekday - 0) if weekday <= 4 else d.replace(day=11)

    def test_phases_weekday(self):
        assert session_phase(datetime(2026, 7, 8, 8, 30, tzinfo=TZ_VN))["phase"] == "pre"
        assert session_phase(datetime(2026, 7, 8, 9, 5, tzinfo=TZ_VN))["phase"] == "ato"
        assert session_phase(datetime(2026, 7, 8, 10, 0, tzinfo=TZ_VN))["phase"] == "morning"
        assert session_phase(datetime(2026, 7, 8, 12, 0, tzinfo=TZ_VN))["phase"] == "lunch"
        assert session_phase(datetime(2026, 7, 8, 13, 30, tzinfo=TZ_VN))["phase"] == "afternoon"
        assert session_phase(datetime(2026, 7, 8, 14, 40, tzinfo=TZ_VN))["phase"] == "atc"
        assert session_phase(datetime(2026, 7, 8, 14, 50, tzinfo=TZ_VN))["phase"] == "putthrough"
        assert session_phase(datetime(2026, 7, 8, 16, 0, tzinfo=TZ_VN))["phase"] == "closed"

    def test_weekend_closed(self):
        assert session_phase(datetime(2026, 7, 11, 10, 0, tzinfo=TZ_VN))["phase"] == "closed"


# ─── Analysis pipeline (monkeypatched upstream) ───────────────────────────────

class _FakeAnalysis:
    def __init__(self, indicators, rec="BUY", buy=12, neutral=8, sell=3):
        self.indicators = indicators
        self.summary = {"RECOMMENDATION": rec, "BUY": buy, "NEUTRAL": neutral, "SELL": sell}


def _bullish_ind(close=30_000.0):
    return {
        "close": close, "open": close * 0.98, "high": close * 1.01, "low": close * 0.975,
        "EMA20": close * 0.97, "EMA50": close * 0.94, "SMA20": close * 0.97, "SMA50": close * 0.95,
        "RSI": 62.0, "MACD.macd": 120.0, "MACD.signal": 80.0,
        "BB.upper": close * 0.995, "BB.lower": close * 0.9, "volume": 1_500_000,
        "ATR": 900.0, "change": 1.8,
    }


@pytest.fixture
def fake_upstream(monkeypatch):
    calls = {}

    def fake_get_multiple_analysis(screener, interval, symbols):
        calls["screener"] = screener
        calls["interval"] = interval
        calls.setdefault("symbols", []).extend(symbols)
        return {s: _FakeAnalysis(_bullish_ind()) for s in symbols}

    monkeypatch.setattr(vn, "get_multiple_analysis", fake_get_multiple_analysis)
    monkeypatch.setattr(vn, "fetch_atr_for_ticker", lambda *a, **k: 900.0)
    monkeypatch.setattr(vn, "_TA_AVAILABLE", True)
    return calls


class TestVnAnalyzeStock:
    def test_routes_to_vietnam_screener(self, fake_upstream):
        out = vn.vn_analyze_stock("fpt", "hose", "1D")
        assert fake_upstream["screener"] == "vietnam"
        assert out["symbol"] == "HOSE:FPT"
        assert out["execution"] == "disabled"
        assert out["mode"] == "prediction_only"

    def test_prediction_direction_bullish(self, fake_upstream):
        out = vn.vn_analyze_stock("FPT", "hose")
        assert out["prediction"]["direction"] == "TĂNG"
        assert 50 <= out["prediction"]["confidence"] <= 95
        assert out["prediction"]["evidence"]

    def test_vn_context_bands_from_change(self, fake_upstream):
        out = vn.vn_analyze_stock("FPT", "hose")
        ctx = out["vn_context"]
        # ref = 30000 / 1.018 ≈ 29,470 → ceiling ≈ 31,500 area, floor ≈ 27,450 area
        assert ctx["reference_price_est"] and 29_000 < ctx["reference_price_est"] < 30_000
        assert ctx["ceiling_est"] and ctx["ceiling_est"] > out["analysis"]["close"]
        assert ctx["floor_est"] and ctx["floor_est"] < out["analysis"]["close"]
        assert ctx["board_lot"] == 100
        assert ctx["settlement"] == "T+2.5"

    def test_unknown_symbol_error(self, monkeypatch):
        monkeypatch.setattr(vn, "_TA_AVAILABLE", True)
        monkeypatch.setattr(vn, "get_multiple_analysis", lambda **k: {})
        out = vn.vn_analyze_stock("XXXX", "hose")
        assert "error" in out


class TestVnTradePlan:
    def test_long_plan_shape(self, fake_upstream):
        out = vn.vn_trade_plan("FPT", "hose", "1D", capital_vnd=200_000_000, risk_pct=1.0)
        plan = out["trade_plan"]
        assert plan["bias"] == "MUA/NẮM GIỮ"
        lo, hi = plan["entry_zone"]
        assert lo < hi
        assert plan["stop_loss"] < lo
        assert plan["targets"] == sorted(plan["targets"])
        assert plan["constraints"]["no_short_selling"] is True

    def test_sizing_respects_board_lot(self, fake_upstream):
        out = vn.vn_trade_plan("FPT", "hose", capital_vnd=200_000_000, risk_pct=1.0)
        qty = out["trade_plan"]["position_sizing"]["suggested_qty"]
        assert qty % 100 == 0
        # risk 2,000,000 VND / (entry-stop ≈ 1.65*ATR = 1485) ≈ 1346 → 1300
        assert qty > 0

    def test_all_levels_on_valid_ticks(self, fake_upstream):
        out = vn.vn_trade_plan("FPT", "hose")
        plan = out["trade_plan"]
        levels = [*plan["entry_zone"], plan["stop_loss"], *plan["targets"]]
        for lv in levels:
            step = price_step("hose", lv)
            assert abs((lv / step) - round(lv / step)) < 1e-6, f"{lv} not on tick {step}"


class TestVnSetupScan:
    def test_breakout_scan_ranks_and_flags(self, fake_upstream, monkeypatch):
        monkeypatch.setattr(vn, "load_symbols", lambda ex: [f"HOSE:S{i}" for i in range(5)])
        out = vn.vn_setup_scan("breakout", "hose", "1D", limit=3)
        assert out["exchange"] == "HOSE"
        assert out["matches"], "bullish fixture should match breakout"
        assert len(out["matches"]) <= 3
        top = out["matches"][0]
        assert top["score"] >= 40 and top["criteria"]
        assert out["execution"] == "disabled"

    def test_unknown_setup_rejected(self, fake_upstream):
        assert "error" in vn.vn_setup_scan("moon", "hose")

    def test_empty_symbol_list_error(self, fake_upstream, monkeypatch):
        monkeypatch.setattr(vn, "load_symbols", lambda ex: [])
        assert "error" in vn.vn_setup_scan("breakout", "hose")


class TestVnMarketOverview:
    def test_overview_shape(self, fake_upstream, monkeypatch):
        monkeypatch.setattr(vn, "load_symbols", lambda ex: [f"HOSE:S{i}" for i in range(8)])
        out = vn.vn_market_overview("1D", limit=5)
        assert set(out["indices"]) == set(vn.VN_INDICES)
        assert out["breadth"]["universe"] == 8
        assert out["breadth"]["advancers"] == 8  # all-bullish fixture
        assert len(out["top_gainers"]) == 5
        assert out["mode"] == "prediction_only"


class TestCoinlistFiles:
    def test_vn_symbol_lists_load(self):
        for ex, prefix in (("hose", "HOSE:"), ("hnx", "HNX:"), ("upcom", "UPCOM:")):
            syms = vn.load_symbols(ex)
            assert len(syms) >= 20, f"{ex} list too small"
            assert all(s.startswith(prefix) for s in syms)

    def test_key_tickers_present(self):
        hose = set(vn.load_symbols("hose"))
        for t in ("HOSE:FPT", "HOSE:VCB", "HOSE:HPG", "HOSE:SSI"):
            assert t in hose


# ─── Lớp 2: nến, cơ bản, gợi ý tổng hợp ──────────────────────────────────────

def _scanner_row(sym="HOSE:FPT", **flags):
    row = {"ticker": sym, "close": 30_000.0, "change": 1.2, "volume": 2_000_000}
    row.update(flags)
    return row


class TestCandleHelpers:
    def test_candle_hits_and_bias_bullish(self):
        row = _scanner_row(**{"Candle.MorningStar": 1, "Candle.Hammer": 1.0,
                              "Candle.Doji": 0, "Candle.Engulfing.Bearish": None})
        hits = vn._candle_hits(row)
        names = {h["pattern"] for h in hits}
        assert names == {"Candle.MorningStar", "Candle.Hammer"}
        bias = vn._candle_bias(hits)
        assert bias["bull_points"] == 4 and bias["bear_points"] == 0
        assert bias["bias"] == "TĂNG"

    def test_candle_bias_conflict_and_empty(self):
        hits = vn._candle_hits(_scanner_row(**{"Candle.Hammer": 1, "Candle.ShootingStar": 1}))
        assert vn._candle_bias(hits)["bias"] == "trung tính"
        assert vn._candle_bias([])["bias"] == "không có mô hình"

    def test_shape_metrics_hammer_reading(self):
        ind = {"open": 100.0, "high": 101.0, "low": 90.0, "close": 100.5}
        m = vn._shape_metrics(ind)
        assert m["lower_shadow_pct"] > 55
        assert "Rút chân" in m["reading"]

    def test_shape_metrics_bad_input(self):
        assert vn._shape_metrics({"open": 1, "high": 1, "low": 1, "close": 1}) is None


class TestVnCandleScan:
    def test_board_scan_ranks(self, monkeypatch):
        rows = [
            _scanner_row("HOSE:AAA", **{"Candle.MorningStar": 1}),
            _scanner_row("HOSE:BBB", **{"Candle.Doji": 1}),
            _scanner_row("HOSE:CCC"),
        ]
        monkeypatch.setattr(vn, "_query_scanner", lambda *a, **k: rows)
        out = vn.vn_candle_scan("hose", "1D", limit=10)
        assert out["universe_scanned"] == 3
        assert len(out["matches"]) == 2  # CCC không có mô hình
        assert out["matches"][0]["symbol"] == "HOSE:AAA"  # 3 điểm > doji 1 điểm
        assert out["execution"] == "disabled"

    def test_single_symbol_detail(self, monkeypatch, fake_upstream):
        monkeypatch.setattr(vn, "_query_scanner",
                            lambda *a, **k: [_scanner_row(**{"Candle.Engulfing.Bullish": 1})])
        out = vn.vn_candle_scan("hose", "1D", symbol="fpt")
        assert out["symbol"] == "HOSE:FPT"
        assert out["candle_bias"]["bias"] in ("nghiêng tăng", "TĂNG")
        assert out.get("shape") is not None  # từ fake_upstream OHLC

    def test_scan_offline_returns_empty(self, monkeypatch):
        monkeypatch.setattr(vn, "_query_scanner", lambda *a, **k: [])
        out = vn.vn_candle_scan("hose")
        assert out["matches"] == []


class TestVnFundamentals:
    def test_merges_core_and_extended(self, monkeypatch):
        core = [{"ticker": "HOSE:FPT", "market_cap_basic": 6e12,
                 "price_earnings_ttm": 12.5, "earnings_per_share_basic_ttm": 4500.0,
                 "sector": "Technology Services", "close": 30000.0, "change": 1.0,
                 "relative_volume_10d_calc": 1.4, "average_volume_30d_calc": 3e6,
                 "Perf.W": 2.0, "Perf.1M": 5.0, "Perf.3M": 10.0, "Perf.YTD": 20.0}]
        ext = [{"ticker": "HOSE:FPT", "price_book_fq": 2.1, "return_on_equity": 21.0,
                "debt_to_equity": 0.5, "dividends_yield_current": 2.0,
                "gross_margin": 38.0, "net_margin": 15.0}]
        calls = iter([core, ext])
        monkeypatch.setattr(vn, "_query_scanner", lambda *a, **k: next(calls))
        out = vn.vn_fundamentals("FPT", "hose")
        v = out["valuation"]
        assert v["market_cap_ty_vnd"] == 6000
        assert "hợp lý" in v["pe_reading"]
        assert v["pb"] == 2.1 and v["roe"] == 21.0
        assert out["mode"] == "prediction_only"

    def test_error_when_scanner_dead(self, monkeypatch):
        monkeypatch.setattr(vn, "_query_scanner", lambda *a, **k: [])
        assert "error" in vn.vn_fundamentals("FPT")

    def test_pe_labels(self):
        assert "âm" in vn._pe_label(None)
        assert "thấp" in vn._pe_label(6)
        assert "hợp lý" in vn._pe_label(12)
        assert "rất cao" in vn._pe_label(30)


class TestMarketRegime:
    def test_risk_on(self, fake_upstream):
        r = vn._market_regime()
        assert r["regime"] == "risk_on"  # fixture toàn tín hiệu tăng
        assert "HOSE:VNINDEX" in r["indices"]

    def test_unknown_when_upstream_dies(self, monkeypatch):
        monkeypatch.setattr(vn, "_TA_AVAILABLE", True)
        def boom(**k):
            raise RuntimeError("net down")
        monkeypatch.setattr(vn, "get_multiple_analysis", boom)
        assert vn._market_regime()["regime"] == "unknown"


class TestVnSuggestStocks:
    def _wire(self, monkeypatch, regime="risk_on"):
        monkeypatch.setattr(vn, "_market_regime",
                            lambda: {"regime": regime, "label": "x", "avg_score": 2, "indices": {}})
        def fake_setup_scan(setup, ex, tf, limit):
            return {"matches": [
                {"symbol": "HOSE:AAA", "score": 80, "close": 30000.0, "change_pct": 2.0,
                 "RSI": 62, "criteria": ["c"]},
                {"symbol": "HOSE:BBB", "score": 55, "close": 15000.0, "change_pct": 1.0,
                 "RSI": 80, "criteria": ["c"]},
            ]}
        monkeypatch.setattr(vn, "vn_setup_scan", fake_setup_scan)
        def fake_query(columns, exchange=None, tickers=None, limit=300):
            if any(c.startswith("Candle.") for c in columns):
                return [_scanner_row("HOSE:AAA", **{"Candle.MorningStar": 1})]
            return [{"ticker": "HOSE:AAA", "market_cap_basic": 6e12, "price_earnings_ttm": 12.0},
                    {"ticker": "HOSE:BBB", "market_cap_basic": 5e11, "price_earnings_ttm": 30.0}]
        monkeypatch.setattr(vn, "_query_scanner", fake_query)

    def test_composite_ranking_and_fields(self, monkeypatch):
        self._wire(monkeypatch)
        out = vn.vn_suggest_stocks("hose", limit=5)
        assert out["regime"]["flag"] == "🟢"
        s = out["suggestions"]
        assert s[0]["symbol"] == "HOSE:AAA"  # setup cao + nến Sao Mai + P/E hợp lý
        assert s[0]["composite_score"] > s[1]["composite_score"]
        assert "news_check" in s[0] and "market-researcher" in s[0]["news_check"]
        assert "vn_trade_plan" in s[0]["next_step"]
        assert out["execution"] == "disabled"

    def test_risk_off_dampens_scores(self, monkeypatch):
        self._wire(monkeypatch, regime="risk_on")
        hi = vn.vn_suggest_stocks("hose")["suggestions"][0]["composite_score"]
        self._wire(monkeypatch, regime="risk_off")
        lo = vn.vn_suggest_stocks("hose")["suggestions"][0]["composite_score"]
        assert lo < hi

    def test_empty_candidates(self, monkeypatch):
        monkeypatch.setattr(vn, "_market_regime", lambda: {"regime": "neutral"})
        monkeypatch.setattr(vn, "vn_setup_scan", lambda *a, **k: {"matches": []})
        out = vn.vn_suggest_stocks("hose")
        assert out["suggestions"] == [] and "đứng ngoài" in out["market_note"]
