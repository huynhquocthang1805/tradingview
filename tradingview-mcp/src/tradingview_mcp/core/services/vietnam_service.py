"""
Vietnam Stock Market Service — HOSE / HNX / UPCOM (OCB Invest workflows).

PREDICTION-ONLY BY DESIGN
=========================
Every function in this module is read-only market analysis. There is no
order-placement, no broker session, no credential handling anywhere in this
file (or in this repository). Outputs are *dự đoán* (predictions) the trader
acts on manually in their own broker UI (e.g. https://invest.ocbs.com.vn).

Market microstructure encoded here
----------------------------------
* Price bands vs reference price:  HOSE ±7%, HNX ±10%, UPCOM ±15%
  (first-listing-day / post-suspension wider bands are noted, not modeled).
* Tick sizes: HOSE 10/50/100 VND by price band; HNX & UPCOM flat 100 VND.
  Ceiling rounds DOWN to tick, floor rounds UP to tick (HSX convention).
* Board lot: 100 shares.
* Settlement: T+2.5 — shares bought on day T are deliverable in the
  afternoon of T+2 (sellable that same afternoon session).
* Trading hours (Asia/Ho_Chi_Minh), HOSE:
  09:00–09:15 ATO · 09:15–11:30 continuous · 11:30–13:00 break ·
  13:00–14:30 continuous · 14:30–14:45 ATC · 14:45–15:00 put-through.

Follows the same conventions as egx_service.py: pure business logic,
graceful degradation, resilience layer for upstream calls.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from tradingview_mcp.core.services.coinlist import load_symbols
from tradingview_mcp.core.services.indicators import compute_change
from tradingview_mcp.core.utils.validators import (
    EXCHANGE_SCREENER,
    get_tv_exchange_prefix,
    normalize_tradingview_symbol,
    sanitize_timeframe,
)

try:  # pragma: no cover - exercised via tests with monkeypatch
    import tradingview_ta  # noqa: F401
    from tradingview_mcp.core.services.screener_provider import (
        fetch_atr_for_ticker,
        resilient_get_multiple_analysis as get_multiple_analysis,
    )
    _TA_AVAILABLE = True
except ImportError:  # pragma: no cover
    _TA_AVAILABLE = False

    def get_multiple_analysis(*_a, **_k):  # type: ignore
        raise RuntimeError("tradingview_ta is not installed")

    def fetch_atr_for_ticker(*_a, **_k):  # type: ignore
        return None


# ─── Market microstructure ────────────────────────────────────────────────────

VN_EXCHANGES = ("hose", "hnx", "upcom")

# Daily price band vs reference price (regular sessions).
PRICE_BANDS: Dict[str, float] = {"hose": 0.07, "hnx": 0.10, "upcom": 0.15}

BOARD_LOT = 100          # shares per even lot on HOSE/HNX
SETTLEMENT = "T+2.5"     # shares arrive the afternoon of T+2

# ICT timezone (no DST).
TZ_VN = timezone(timedelta(hours=7))


def price_step(exchange: str, price: float) -> float:
    """Tick size in VND for *price* on *exchange* (equities, even lot)."""
    ex = (exchange or "").strip().lower()
    if ex == "hose":
        if price < 10_000:
            return 10.0
        if price < 50_000:
            return 50.0
        return 100.0
    # HNX & UPCOM quote equities with a flat 100 VND tick.
    return 100.0


def round_to_tick(price: float, exchange: str, direction: str = "nearest") -> float:
    """Round *price* to a valid tick. direction: 'down' | 'up' | 'nearest'."""
    if price is None or price <= 0:
        return 0.0
    step = price_step(exchange, price)
    q = price / step
    if direction == "down":
        q = math.floor(q + 1e-9)
    elif direction == "up":
        q = math.ceil(q - 1e-9)
    else:
        q = round(q)
    return round(q * step, 2)


def band_limits(exchange: str, reference_price: float) -> Dict[str, Optional[float]]:
    """Ceiling (trần) / floor (sàn) for a reference price on an exchange.

    HSX convention: ceiling rounds DOWN to tick, floor rounds UP to tick,
    so both stay strictly inside the ±band.
    """
    ex = (exchange or "").strip().lower()
    band = PRICE_BANDS.get(ex)
    if not band or not reference_price or reference_price <= 0:
        return {"ceiling": None, "floor": None, "band_pct": None}
    return {
        "ceiling": round_to_tick(reference_price * (1 + band), ex, "down"),
        "floor": round_to_tick(reference_price * (1 - band), ex, "up"),
        "band_pct": round(band * 100, 2),
    }


def session_phase(now: Optional[datetime] = None) -> Dict[str, str]:
    """Current HOSE session phase in Asia/Ho_Chi_Minh time."""
    now = (now or datetime.now(TZ_VN)).astimezone(TZ_VN)
    hm = now.hour * 60 + now.minute
    weekday = now.weekday()  # 0=Mon
    if weekday >= 5:
        phase, label = "closed", "Cuối tuần — thị trường đóng cửa"
    elif hm < 9 * 60:
        phase, label = "pre", "Trước giờ — chuẩn bị phiên (ATO 09:00)"
    elif hm < 9 * 60 + 15:
        phase, label = "ato", "Phiên ATO (khớp lệnh định kỳ mở cửa)"
    elif hm < 11 * 60 + 30:
        phase, label = "morning", "Phiên sáng — khớp lệnh liên tục"
    elif hm < 13 * 60:
        phase, label = "lunch", "Nghỉ trưa (11:30–13:00)"
    elif hm < 14 * 60 + 30:
        phase, label = "afternoon", "Phiên chiều — khớp lệnh liên tục"
    elif hm < 14 * 60 + 45:
        phase, label = "atc", "Phiên ATC (khớp lệnh định kỳ đóng cửa)"
    elif hm < 15 * 60:
        phase, label = "putthrough", "Giao dịch thỏa thuận sau ATC"
    else:
        phase, label = "closed", "Đã đóng cửa — dữ liệu cuối phiên"
    return {"phase": phase, "label": label, "local_time": now.strftime("%Y-%m-%d %H:%M ICT")}


def _sanitize_vn_exchange(exchange: str, default: str = "hose") -> str:
    ex = (exchange or "").strip().lower()
    if ex in ("vn", ""):
        return default
    return ex if ex in VN_EXCHANGES else default


# ─── Internal analysis helpers ────────────────────────────────────────────────

_REC_VI = {
    "STRONG_BUY": "Mua mạnh",
    "BUY": "Mua",
    "NEUTRAL": "Trung lập",
    "SELL": "Bán",
    "STRONG_SELL": "Bán mạnh",
}


def _summarize(ind: Dict[str, Any], summary: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compact indicator snapshot shared by all VN tools."""
    close = ind.get("close")
    open_ = ind.get("open")
    out = {
        "close": close,
        "change_pct": round(compute_change(open_, close), 2) if close and open_ else None,
        "volume": ind.get("volume"),
        "RSI": ind.get("RSI"),
        "EMA20": ind.get("EMA20"),
        "EMA50": ind.get("EMA50"),
        "SMA20": ind.get("SMA20"),
        "SMA50": ind.get("SMA50"),
        "MACD": ind.get("MACD.macd"),
        "MACD_signal": ind.get("MACD.signal"),
        "BB_upper": ind.get("BB.upper"),
        "BB_lower": ind.get("BB.lower"),
        "ATR": ind.get("ATR"),
        "high": ind.get("high"),
        "low": ind.get("low"),
    }
    if summary:
        rec = summary.get("RECOMMENDATION")
        out["recommendation"] = rec
        out["recommendation_vi"] = _REC_VI.get(rec, rec)
        out["signals"] = {
            "buy": summary.get("BUY"),
            "neutral": summary.get("NEUTRAL"),
            "sell": summary.get("SELL"),
        }
    return out


def _direction_score(s: Dict[str, Any]) -> Dict[str, Any]:
    """Blend indicator evidence into a direction + 0-100 confidence score.

    Transparent, deterministic heuristic (documented per-signal) so the
    risk-manager agent can audit every prediction.
    """
    score = 0.0
    notes: List[str] = []
    close, rsi = s.get("close"), s.get("RSI")
    ema20, ema50 = s.get("EMA20"), s.get("EMA50")
    macd, macd_sig = s.get("MACD"), s.get("MACD_signal")
    chg = s.get("change_pct")

    if close and ema20:
        if close > ema20:
            score += 1; notes.append("Giá trên EMA20 (xu hướng ngắn hạn tăng)")
        else:
            score -= 1; notes.append("Giá dưới EMA20 (xu hướng ngắn hạn giảm)")
    if ema20 and ema50:
        if ema20 > ema50:
            score += 1; notes.append("EMA20 > EMA50 (cấu trúc tăng)")
        else:
            score -= 1; notes.append("EMA20 < EMA50 (cấu trúc giảm)")
    if macd is not None and macd_sig is not None:
        if macd > macd_sig:
            score += 1; notes.append("MACD cắt lên đường tín hiệu")
        else:
            score -= 1; notes.append("MACD dưới đường tín hiệu")
    if rsi is not None:
        if rsi >= 70:
            score -= 0.5; notes.append(f"RSI {rsi:.0f} — vùng quá mua, cẩn trọng đu đỉnh")
        elif rsi >= 55:
            score += 1; notes.append(f"RSI {rsi:.0f} — động lượng tích cực")
        elif rsi <= 30:
            score += 0.5; notes.append(f"RSI {rsi:.0f} — quá bán, khả năng hồi kỹ thuật")
        elif rsi <= 45:
            score -= 1; notes.append(f"RSI {rsi:.0f} — động lượng yếu")
    if chg is not None:
        if chg > 0:
            score += 0.5
        elif chg < 0:
            score -= 0.5

    max_abs = 5.0
    direction = "TĂNG" if score > 0.5 else "GIẢM" if score < -0.5 else "ĐI NGANG"
    confidence = min(95, round(50 + (abs(score) / max_abs) * 45))
    return {"direction": direction, "score": round(score, 2), "confidence": confidence, "evidence": notes}


def _prediction_disclaimer() -> Dict[str, Any]:
    return {
        "mode": "prediction_only",
        "execution": "disabled",
        "note": (
            "Đây là dự đoán/phân tích kỹ thuật, KHÔNG phải lệnh giao dịch và không "
            "phải khuyến nghị đầu tư. Hệ thống không kết nối API đặt lệnh nào. "
            "Quyết định cuối cùng do bạn thực hiện thủ công trên OCB Invest."
        ),
    }


# ─── Public API ───────────────────────────────────────────────────────────────

VN_INDICES = ["HOSE:VNINDEX", "HOSE:VN30", "HNX:HNXINDEX"]


def vn_market_overview(timeframe: str = "1D", limit: int = 10) -> Dict[str, Any]:
    """Snapshot of VN indices + breadth/top movers across the HOSE universe."""
    if not _TA_AVAILABLE:
        return {"error": "tradingview_ta not installed"}
    tf = sanitize_timeframe(timeframe, "1D")
    out: Dict[str, Any] = {
        "market": "vietnam",
        "timeframe": tf,
        "session": session_phase(),
        "indices": {},
        "breadth": {},
        "top_gainers": [],
        "top_losers": [],
        **_prediction_disclaimer(),
    }

    try:
        idx = get_multiple_analysis(screener="vietnam", interval=tf, symbols=VN_INDICES)
    except Exception as exc:
        return {**out, "error": f"Index fetch failed: {exc!r}"}
    for sym, a in (idx or {}).items():
        if a is None:
            continue
        out["indices"][sym] = _summarize(a.indicators, a.summary)

    symbols = load_symbols("hose")
    rows: List[Dict[str, Any]] = []
    batch = 100
    for i in range(0, min(len(symbols), 300), batch):
        try:
            got = get_multiple_analysis(screener="vietnam", interval=tf, symbols=symbols[i:i + batch])
        except Exception:
            continue
        for sym, a in (got or {}).items():
            if a is None:
                continue
            s = _summarize(a.indicators, a.summary)
            if s.get("close") and s.get("change_pct") is not None:
                rows.append({"symbol": sym, **s})

    ups = [r for r in rows if (r.get("change_pct") or 0) > 0]
    downs = [r for r in rows if (r.get("change_pct") or 0) < 0]
    out["breadth"] = {
        "advancers": len(ups),
        "decliners": len(downs),
        "unchanged": len(rows) - len(ups) - len(downs),
        "universe": len(rows),
    }
    rows.sort(key=lambda r: r.get("change_pct") or 0, reverse=True)
    keep = ("symbol", "close", "change_pct", "volume", "RSI", "recommendation")
    out["top_gainers"] = [{k: r.get(k) for k in keep} for r in rows[: max(1, limit)]]
    out["top_losers"] = [{k: r.get(k) for k in keep} for r in rows[-max(1, limit):]][::-1]
    return out


def vn_analyze_stock(symbol: str, exchange: str = "hose", timeframe: str = "1D") -> Dict[str, Any]:
    """Deep single-symbol analysis with VN market context (bands, lot, T+2.5)."""
    if not _TA_AVAILABLE:
        return {"error": "tradingview_ta not installed"}
    ex = _sanitize_vn_exchange(exchange)
    tf = sanitize_timeframe(timeframe, "1D")
    full = normalize_tradingview_symbol(symbol, ex)

    try:
        got = get_multiple_analysis(screener="vietnam", interval=tf, symbols=[full])
    except Exception as exc:
        return {"error": f"Analysis failed: {exc!r}", "symbol": full}
    a = (got or {}).get(full)
    if a is None:
        return {
            "error": f"No data for {full}",
            "hint": "Kiểm tra mã/sàn — ví dụ FPT (hose), SHS (hnx), ACV (upcom).",
        }

    ind = dict(a.indicators)
    if ind.get("ATR") is None:
        atr = fetch_atr_for_ticker(full, "vietnam", tf)
        if atr is not None:
            ind["ATR"] = atr

    s = _summarize(ind, a.summary)
    verdict = _direction_score(s)
    close = s.get("close") or 0.0

    # Reference price for band math: daily change on TradingView is vs the
    # previous close, which IS the reference price for a regular session.
    ref = None
    chg = ind.get("change")  # percent vs prev close when provided upstream
    if chg is not None and close:
        try:
            ref = close / (1 + float(chg) / 100.0)
        except ZeroDivisionError:
            ref = None
    bands = band_limits(ex, ref) if ref else {"ceiling": None, "floor": None, "band_pct": round(PRICE_BANDS[ex] * 100, 2)}

    return {
        "symbol": full,
        "exchange": ex.upper(),
        "timeframe": tf,
        "session": session_phase(),
        "analysis": s,
        "prediction": verdict,
        "vn_context": {
            "reference_price_est": round(ref, 0) if ref else None,
            "ceiling_est": bands.get("ceiling"),
            "floor_est": bands.get("floor"),
            "daily_band_pct": bands.get("band_pct"),
            "tick_size": price_step(ex, close) if close else None,
            "board_lot": BOARD_LOT,
            "settlement": SETTLEMENT,
            "t_plus_note": "Cổ phiếu mua hôm nay về tài khoản chiều T+2 — chỉ bán được từ phiên chiều T+2.",
        },
        **_prediction_disclaimer(),
    }


def vn_trade_plan(
    symbol: str,
    exchange: str = "hose",
    timeframe: str = "1D",
    capital_vnd: float = 100_000_000,
    risk_pct: float = 1.0,
) -> Dict[str, Any]:
    """Prediction-only trade plan: entry zone, ATR stop, targets, sizing hint.

    Sizing uses the classic fixed-fractional rule: risk_amount = capital *
    risk_pct%; qty = risk_amount / (entry - stop), rounded DOWN to board lot.
    """
    base = vn_analyze_stock(symbol, exchange, timeframe)
    if base.get("error"):
        return base
    ex = _sanitize_vn_exchange(exchange)
    s = base["analysis"]
    close = s.get("close")
    atr = s.get("ATR")
    if not close:
        return {"error": f"No price for {base['symbol']}"}
    if not atr or atr <= 0:
        atr = close * 0.02  # conservative fallback: 2% daily range
        atr_src = "fallback (2% of price)"
    else:
        atr_src = "ATR(14)"

    direction = base["prediction"]["direction"]
    long_bias = direction != "GIẢM"

    if long_bias:
        entry_lo = round_to_tick(close - 0.35 * atr, ex, "down")
        entry_hi = round_to_tick(close + 0.15 * atr, ex, "up")
        stop = round_to_tick(close - 1.5 * atr, ex, "down")
        t1 = round_to_tick(close + 1.0 * atr, ex, "down")
        t2 = round_to_tick(close + 2.0 * atr, ex, "down")
        t3 = round_to_tick(close + 3.0 * atr, ex, "down")
    else:
        # No short-selling for retail VN equities — a bearish read is an
        # exit/avoid plan, not a short setup.
        entry_lo = entry_hi = None
        stop = round_to_tick(close - 1.0 * atr, ex, "down")
        t1 = round_to_tick(close - 1.5 * atr, ex, "down")
        t2 = round_to_tick(close - 2.5 * atr, ex, "down")
        t3 = None

    risk_amount = max(0.0, capital_vnd) * max(0.0, risk_pct) / 100.0
    qty = 0
    if long_bias and entry_hi and stop and entry_hi > stop and risk_amount > 0:
        raw = risk_amount / (entry_hi - stop)
        qty = int(raw // BOARD_LOT) * BOARD_LOT

    rr = None
    if long_bias and entry_hi and stop and t2 and entry_hi > stop:
        rr = round((t2 - entry_hi) / (entry_hi - stop), 2)

    plan = {
        "bias": "MUA/NẮM GIỮ" if long_bias else "TRÁNH/THOÁT",
        "entry_zone": [entry_lo, entry_hi] if long_bias else None,
        "stop_loss": stop,
        "targets": [t for t in (t1, t2, t3) if t],
        "risk_reward_t2": rr,
        "atr_used": round(atr, 2),
        "atr_source": atr_src,
        "position_sizing": {
            "capital_vnd": capital_vnd,
            "risk_pct": risk_pct,
            "risk_amount_vnd": round(risk_amount),
            "suggested_qty": qty,
            "board_lot": BOARD_LOT,
            "max_position_note": "Tuân theo RISK.md: không vượt giới hạn %NAV mỗi vị thế.",
        },
        "constraints": {
            "no_short_selling": True,
            "settlement": SETTLEMENT,
            "band_note": "Mục tiêu/dừng lỗ trong ngày không thể vượt trần/sàn biên độ.",
        },
    }
    return {**base, "trade_plan": plan}


def vn_setup_scan(
    setup: str = "breakout",
    exchange: str = "hose",
    timeframe: str = "1D",
    limit: int = 10,
) -> Dict[str, Any]:
    """Scan a VN board for breakout / pullback / volume setups, ranked 0-100.

    Scoring is deliberately simple and fully disclosed in each row's
    `criteria` so the skills (breakout/pullback) can post-process honestly.
    """
    if not _TA_AVAILABLE:
        return {"error": "tradingview_ta not installed"}
    ex = _sanitize_vn_exchange(exchange)
    tf = sanitize_timeframe(timeframe, "1D")
    setup = (setup or "breakout").strip().lower()
    if setup not in ("breakout", "pullback", "volume"):
        return {"error": f"Unknown setup '{setup}'. Use breakout | pullback | volume."}

    symbols = load_symbols(ex)
    if not symbols:
        return {"error": f"No symbol list for exchange '{ex}'. Check coinlist/{ex}.txt"}

    rows: List[Dict[str, Any]] = []
    batch = 100
    scanned = 0
    for i in range(0, min(len(symbols), 400), batch):
        try:
            got = get_multiple_analysis(screener="vietnam", interval=tf, symbols=symbols[i:i + batch])
        except Exception:
            continue
        for sym, a in (got or {}).items():
            if a is None:
                continue
            scanned += 1
            s = _summarize(a.indicators, a.summary)
            close, rsi = s.get("close"), s.get("RSI")
            ema20, ema50 = s.get("EMA20"), s.get("EMA50")
            bb_up, bb_lo = s.get("BB_upper"), s.get("BB_lower")
            chg = s.get("change_pct") or 0
            if not close:
                continue

            score = 0.0
            crit: List[str] = []
            if setup == "breakout":
                if bb_up and close > bb_up:
                    score += 35; crit.append("Đóng cửa trên dải Bollinger trên")
                if ema20 and ema50 and close > ema20 > ema50:
                    score += 25; crit.append("Giá > EMA20 > EMA50")
                if rsi and 55 <= rsi < 75:
                    score += 20; crit.append(f"RSI {rsi:.0f} trong vùng breakout khỏe")
                if chg > 2:
                    score += 20; crit.append(f"Nến tăng mạnh +{chg:.1f}%")
                elif chg > 0:
                    score += 10; crit.append(f"Nến tăng +{chg:.1f}%")
            elif setup == "pullback":
                if ema20 and ema50 and ema20 > ema50:
                    score += 30; crit.append("Xu hướng tăng (EMA20 > EMA50)")
                if ema20 and abs(close - ema20) / ema20 <= 0.02:
                    score += 30; crit.append("Giá bám sát EMA20 (±2%) — điểm hồi")
                if rsi and 40 <= rsi <= 55:
                    score += 25; crit.append(f"RSI {rsi:.0f} hạ nhiệt, chưa gãy")
                if -2.5 < chg <= 0.5:
                    score += 15; crit.append("Nến điều chỉnh nhẹ")
            else:  # volume
                if chg > 1.5:
                    score += 30; crit.append(f"Giá tăng +{chg:.1f}%")
                if rsi and rsi >= 55:
                    score += 25; crit.append(f"RSI {rsi:.0f} xác nhận động lượng")
                if bb_up and close >= bb_up * 0.99:
                    score += 20; crit.append("Áp sát/vượt dải BB trên")
                if ema20 and close > ema20:
                    score += 25; crit.append("Giá trên EMA20")

            if score >= 40:
                rows.append({
                    "symbol": sym,
                    "close": close,
                    "change_pct": chg,
                    "RSI": rsi,
                    "volume": s.get("volume"),
                    "recommendation": s.get("recommendation"),
                    "score": round(score),
                    "criteria": crit,
                    "flag": "🚩 ưu tiên" if score >= 75 else ("👀 theo dõi" if score >= 55 else "· tham khảo"),
                })

    rows.sort(key=lambda r: r["score"], reverse=True)
    return {
        "market": "vietnam",
        "exchange": ex.upper(),
        "setup": setup,
        "timeframe": tf,
        "session": session_phase(),
        "universe_scanned": scanned,
        "matches": rows[: max(1, limit)],
        **_prediction_disclaimer(),
    }


# ═══════════════════════════════════════════════════════════════════════════
# Lớp 2 — Mô hình nến, phân tích cơ bản, và bộ tổng hợp gợi ý cổ phiếu
# (vẫn 100% read-only / prediction-only)
# ═══════════════════════════════════════════════════════════════════════════

# Cột mô hình nến của TradingView scanner → (tên tiếng Việt, hướng, trọng số).
# Trọng số ~ độ tin cậy thống kê tương đối: mô hình 3 nến > 2 nến > 1 nến.
CANDLE_COLUMNS: Dict[str, tuple] = {
    "Candle.3WhiteSoldiers":    ("Ba chàng lính trắng", "bull", 3),
    "Candle.MorningStar":       ("Sao Mai", "bull", 3),
    "Candle.Engulfing.Bullish": ("Nhấn chìm tăng", "bull", 2),
    "Candle.Harami.Bullish":    ("Harami tăng", "bull", 2),
    "Candle.Kicking.Bullish":   ("Kicking tăng", "bull", 2),
    "Candle.Hammer":            ("Búa — rút chân", "bull", 1),
    "Candle.InvertedHammer":    ("Búa ngược", "bull", 1),
    "Candle.Doji.Dragonfly":    ("Doji chuồn chuồn", "bull", 1),
    "Candle.Marubozu.White":    ("Marubozu trắng", "bull", 1),
    "Candle.LongShadow.Lower":  ("Bóng dưới dài — cầu bắt đáy", "bull", 1),
    "Candle.3BlackCrows":       ("Ba con quạ đen", "bear", 3),
    "Candle.EveningStar":       ("Sao Hôm", "bear", 3),
    "Candle.Engulfing.Bearish": ("Nhấn chìm giảm", "bear", 2),
    "Candle.Harami.Bearish":    ("Harami giảm", "bear", 2),
    "Candle.Kicking.Bearish":   ("Kicking giảm", "bear", 2),
    "Candle.ShootingStar":      ("Sao băng", "bear", 1),
    "Candle.HangingMan":        ("Người treo", "bear", 1),
    "Candle.Marubozu.Black":    ("Marubozu đen", "bear", 1),
    "Candle.Doji.Gravestone":   ("Doji bia mộ", "bear", 1),
    "Candle.LongShadow.Upper":  ("Bóng trên dài — áp lực bán", "bear", 1),
    "Candle.Doji":              ("Doji — lưỡng lự", "neutral", 1),
    "Candle.SpinningTop.White": ("Con xoay trắng", "neutral", 1),
    "Candle.SpinningTop.Black": ("Con xoay đen", "neutral", 1),
}

# Cột cơ bản: tách "core" (chắc chắn tồn tại) và "extended" (có thể thiếu ở
# một số mã/thị trường) để một cột lỗi không làm hỏng cả truy vấn.
FUNDAMENTAL_CORE_COLS = [
    "market_cap_basic", "price_earnings_ttm", "earnings_per_share_basic_ttm",
    "sector", "relative_volume_10d_calc", "average_volume_30d_calc",
    "Perf.W", "Perf.1M", "Perf.3M", "Perf.YTD",
]
FUNDAMENTAL_EXT_COLS = [
    "price_book_fq", "return_on_equity", "debt_to_equity",
    "dividends_yield_current", "gross_margin", "net_margin",
]


def _query_scanner(columns: List[str], exchange: Optional[str] = None,
                   tickers: Optional[List[str]] = None, limit: int = 300):
    """Chạy 1 truy vấn scanner /vietnam/ qua lớp resilience của repo.

    Trả về list[dict] mỗi phần tử {"ticker": ..., <col>: ...}; [] khi lỗi.
    """
    try:
        from tradingview_screener import Query
        from tradingview_screener.column import Column
        from tradingview_mcp.core.services.screener_provider import _scan_with_retry
    except Exception:
        return []
    q = Query().set_markets("vietnam").select(*columns)
    if tickers:
        q = q.set_tickers(*tickers)
    elif exchange:
        q = q.where(Column("exchange") == exchange.upper())
    q = q.limit(limit)
    try:
        cache_key = ("vn_q_v1", tuple(columns), exchange,
                     tuple(tickers) if tickers else None, limit)
        _, df = _scan_with_retry(q, cache_key=cache_key)
    except Exception:
        return []
    if df is None or getattr(df, "empty", True):
        return []
    out = []
    for _, row in df.iterrows():
        d = {"ticker": row.get("ticker")}
        for c in columns:
            d[c] = row.get(c)
        out.append(d)
    return out


def _candle_hits(row: Dict[str, Any]) -> List[Dict[str, Any]]:
    hits = []
    for col, (vi, side, w) in CANDLE_COLUMNS.items():
        v = row.get(col)
        try:
            flag = v is not None and float(v) >= 1
        except (TypeError, ValueError):
            flag = False
        if flag:
            hits.append({"pattern": col, "name_vi": vi, "side": side, "weight": w})
    return hits


def _candle_bias(hits: List[Dict[str, Any]]) -> Dict[str, Any]:
    bull = sum(h["weight"] for h in hits if h["side"] == "bull")
    bear = sum(h["weight"] for h in hits if h["side"] == "bear")
    neutral = sum(h["weight"] for h in hits if h["side"] == "neutral")
    if bull > bear:
        label = "TĂNG" if bull - bear >= 2 else "nghiêng tăng"
    elif bear > bull:
        label = "GIẢM" if bear - bull >= 2 else "nghiêng giảm"
    else:
        label = "trung tính" if (bull + bear + neutral) else "không có mô hình"
    return {"bull_points": bull, "bear_points": bear, "neutral_points": neutral, "bias": label}


def _shape_metrics(ind: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Đo hình thái nến hiện tại từ OHLC (thân/bóng theo % biên độ nến)."""
    o, h, l, c = ind.get("open"), ind.get("high"), ind.get("low"), ind.get("close")
    if None in (o, h, l, c) or h is None or l is None or h <= l:
        return None
    rng = h - l
    body = abs(c - o)
    upper = h - max(o, c)
    lower = min(o, c) - l
    m = {
        "body_pct": round(body / rng * 100, 1),
        "upper_shadow_pct": round(upper / rng * 100, 1),
        "lower_shadow_pct": round(lower / rng * 100, 1),
        "color": "xanh" if c >= o else "đỏ",
    }
    # Đọc nhanh bằng tiếng Việt — ưu tiên bóng nến trước (búa/sao băng có thân
    # nhỏ nhưng KHÔNG phải doji), rồi mới tới thân.
    if m["lower_shadow_pct"] >= 55:
        m["reading"] = "Rút chân mạnh — cầu chủ động, tín hiệu đảo chiều tăng nếu kèm khối lượng"
    elif m["upper_shadow_pct"] >= 55:
        m["reading"] = "Bóng trên dài — bị bán khi lên, cẩn trọng"
    elif m["body_pct"] <= 10:
        m["reading"] = "Doji/lưỡng lự — chờ nến xác nhận"
    elif m["body_pct"] >= 80:
        m["reading"] = "Marubozu — lực một chiều dứt khoát"
    else:
        m["reading"] = "Nến thân vừa — theo xu hướng hiện hành"
    return m


def vn_candle_scan(
    exchange: str = "hose",
    timeframe: str = "1D",
    limit: int = 15,
    symbol: Optional[str] = None,
) -> Dict[str, Any]:
    """Quét mô hình nến trên một sàn VN, hoặc đọc nến chi tiết 1 mã (symbol=...).

    Nguồn: cột Candle.* của TradingView scanner (khung 1D/1W) + hình thái
    OHLC nến hiện tại. Read-only.
    """
    ex = _sanitize_vn_exchange(exchange)
    tf = sanitize_timeframe(timeframe, "1D")
    if tf not in ("1D", "1W"):
        tf = "1D"
    suffix = "" if tf == "1D" else "|1W"
    cols = [f"{c}{suffix}" for c in CANDLE_COLUMNS] + ["close", "change", "volume"]

    def _strip(row: Dict[str, Any]) -> Dict[str, Any]:
        if not suffix:
            return row
        return {(k.replace(suffix, "") if isinstance(k, str) else k): v for k, v in row.items()}

    if symbol:
        full = normalize_tradingview_symbol(symbol, ex)
        rows = _query_scanner(cols, tickers=[full], limit=1)
        base: Dict[str, Any] = {
            "symbol": full, "timeframe": tf, "session": session_phase(),
            **_prediction_disclaimer(),
        }
        if rows:
            row = _strip(rows[0])
            hits = _candle_hits(row)
            base["patterns"] = hits
            base["candle_bias"] = _candle_bias(hits)
            base["close"] = row.get("close")
            base["change_pct"] = row.get("change")
        else:
            base["patterns"] = []
            base["candle_bias"] = _candle_bias([])
            base["note"] = "Scanner không trả cột nến (mạng/cột thiếu) — dùng hình thái OHLC bên dưới."
        if _TA_AVAILABLE:
            try:
                got = get_multiple_analysis(screener="vietnam", interval=tf, symbols=[full])
                a = (got or {}).get(full)
                if a is not None:
                    base["shape"] = _shape_metrics(a.indicators)
            except Exception:
                pass
        return base

    rows = _query_scanner(cols, exchange=get_tv_exchange_prefix(ex), limit=400)
    found = []
    for r in rows:
        r = _strip(r)
        hits = _candle_hits(r)
        if not hits:
            continue
        bias = _candle_bias(hits)
        strength = abs(bias["bull_points"] - bias["bear_points"]) or 1
        found.append({
            "symbol": r.get("ticker"),
            "close": r.get("close"),
            "change_pct": r.get("change"),
            "volume": r.get("volume"),
            "patterns": [h["name_vi"] for h in hits],
            "bias": bias["bias"],
            "strength": strength,
        })
    found.sort(key=lambda x: x["strength"], reverse=True)
    return {
        "market": "vietnam", "exchange": ex.upper(), "timeframe": tf,
        "session": session_phase(),
        "universe_scanned": len(rows),
        "matches": found[: max(1, limit)],
        "guidance": "Mô hình nến cần xác nhận khối lượng + bối cảnh (xem skill mo-hinh-nen).",
        **_prediction_disclaimer(),
    }


def _pe_label(pe: Optional[float]) -> str:
    if pe is None or pe <= 0:
        return "P/E âm/không có — thận trọng (lỗ hoặc lợi nhuận bất thường)"
    if pe < 8:
        return "định giá thấp so với bình quân VNINDEX (~12-15) — kiểm tra vì sao rẻ"
    if pe <= 15:
        return "định giá vùng hợp lý so với bình quân VNINDEX"
    if pe <= 25:
        return "định giá cao — cần tăng trưởng EPS tương xứng"
    return "định giá rất cao — rủi ro điều chỉnh khi kỳ vọng đổ vỡ"


def vn_fundamentals(symbol: str, exchange: str = "hose") -> Dict[str, Any]:
    """Ảnh chụp cơ bản (vi mô) một mã: vốn hóa, P/E, EPS, ngành, hiệu suất giá.

    Cột mở rộng (P/B, ROE, nợ/VCSH, cổ tức, biên lãi) có thể None tùy dữ liệu.
    """
    ex = _sanitize_vn_exchange(exchange)
    full = normalize_tradingview_symbol(symbol, ex)
    core = _query_scanner(FUNDAMENTAL_CORE_COLS + ["close", "change"], tickers=[full], limit=1)
    ext = _query_scanner(FUNDAMENTAL_EXT_COLS, tickers=[full], limit=1)
    if not core and not ext:
        return {"error": f"Không lấy được dữ liệu cơ bản cho {full}",
                "hint": "Kiểm tra mạng tới scanner.tradingview.com hoặc thử lại sau."}
    row = {**(core[0] if core else {}), **(ext[0] if ext else {})}
    mc = row.get("market_cap_basic")
    pe = row.get("price_earnings_ttm")
    out = {
        "symbol": full,
        "exchange": ex.upper(),
        "sector": row.get("sector"),
        "close": row.get("close"),
        "change_pct": row.get("change"),
        "valuation": {
            "market_cap_vnd": mc,
            "market_cap_ty_vnd": round(mc / 1e9, 0) if mc else None,
            "pe_ttm": pe,
            "pe_reading": _pe_label(pe),
            "eps_ttm": row.get("earnings_per_share_basic_ttm"),
            "pb": row.get("price_book_fq"),
            "roe": row.get("return_on_equity"),
            "debt_to_equity": row.get("debt_to_equity"),
            "dividend_yield_pct": row.get("dividends_yield_current"),
            "gross_margin": row.get("gross_margin"),
            "net_margin": row.get("net_margin"),
        },
        "price_performance_pct": {
            "1_tuan": row.get("Perf.W"),
            "1_thang": row.get("Perf.1M"),
            "3_thang": row.get("Perf.3M"),
            "ytd": row.get("Perf.YTD"),
        },
        "liquidity": {
            "relative_volume_10d": row.get("relative_volume_10d_calc"),
            "avg_volume_30d": row.get("average_volume_30d_calc"),
        },
        "notes": [
            "P/B & ROE quan trọng hơn P/E với ngân hàng; P/E vô nghĩa với công ty đang lỗ.",
            "Đối chiếu KQKD quý mới nhất và tin tức trước khi kết luận (dùng market-researcher).",
        ],
        **_prediction_disclaimer(),
    }
    return out


def _market_regime() -> Dict[str, Any]:
    """Chế độ thị trường từ VNINDEX + VN30: risk_on / neutral / risk_off."""
    if not _TA_AVAILABLE:
        return {"regime": "unknown", "note": "tradingview_ta not installed"}
    try:
        got = get_multiple_analysis(screener="vietnam", interval="1D",
                                    symbols=["HOSE:VNINDEX", "HOSE:VN30"])
    except Exception as exc:
        return {"regime": "unknown", "note": f"index fetch failed: {exc!r}"}
    scores = []
    detail = {}
    for sym, a in (got or {}).items():
        if a is None:
            continue
        s = _summarize(a.indicators, a.summary)
        v = _direction_score(s)
        scores.append(v["score"])
        detail[sym] = {"close": s.get("close"), "change_pct": s.get("change_pct"),
                       "direction": v["direction"], "score": v["score"]}
    if not scores:
        return {"regime": "unknown", "note": "no index data"}
    avg = sum(scores) / len(scores)
    regime = "risk_on" if avg >= 1 else ("risk_off" if avg <= -1 else "neutral")
    label = {"risk_on": "Thuận lợi — ưu tiên setup tấn công",
             "neutral": "Trung tính — chọn lọc, giữ kỷ luật",
             "risk_off": "Rủi ro cao — phòng thủ, hạ tỷ trọng, chỉ theo dõi"}[regime]
    return {"regime": regime, "label": label, "avg_score": round(avg, 2), "indices": detail}


def vn_suggest_stocks(
    exchange: str = "hose",
    limit: int = 5,
    capital_vnd: float = 100_000_000,
    risk_pct: float = 1.0,
) -> Dict[str, Any]:
    """Gợi ý cổ phiếu TỔNG HỢP: chế độ thị trường → setup kỹ thuật →
    mô hình nến → sàng lọc cơ bản → điểm hợp nhất 0-100.

    Phần định lượng chạy tại đây; phần ĐỊNH TÍNH (tin tức thế giới/VN, xúc tác)
    do agent market-researcher bổ sung — mỗi gợi ý có trường `news_check`
    đánh dấu việc cần làm. KHÔNG phải khuyến nghị đầu tư; không đặt lệnh.
    """
    ex = _sanitize_vn_exchange(exchange)
    regime = _market_regime()

    # 1) Ứng viên từ 3 loại setup
    candidates: Dict[str, Dict[str, Any]] = {}
    for setup in ("breakout", "pullback", "volume"):
        try:
            res = vn_setup_scan(setup, ex, "1D", limit=10)
        except Exception:
            continue
        for m in (res.get("matches") or []):
            sym = m["symbol"]
            cur = candidates.setdefault(sym, {"symbol": sym, "setups": {}, "best_setup_score": 0})
            cur["setups"][setup] = m["score"]
            cur["best_setup_score"] = max(cur["best_setup_score"], m["score"])
            cur["close"] = m.get("close")
            cur["change_pct"] = m.get("change_pct")
            cur["RSI"] = m.get("RSI")
            cur["criteria"] = m.get("criteria")
    if not candidates:
        return {"regime": regime, "suggestions": [],
                **_prediction_disclaimer(),
                "market_note": "Không có ứng viên đạt ngưỡng hôm nay — đứng ngoài cũng là một vị thế."}

    tickers = list(candidates.keys())[:30]

    # 2) Nến (một truy vấn cho cả rổ)
    candle_rows = {r.get("ticker"): r for r in
                   _query_scanner(list(CANDLE_COLUMNS) + ["close"], tickers=tickers, limit=len(tickers))}
    # 3) Cơ bản core (một truy vấn cho cả rổ)
    fund_rows = {r.get("ticker"): r for r in
                 _query_scanner(FUNDAMENTAL_CORE_COLS, tickers=tickers, limit=len(tickers))}

    mult = {"risk_on": 1.0, "neutral": 0.9, "risk_off": 0.7, "unknown": 0.85}[regime.get("regime", "unknown")]
    suggestions = []
    for sym, c in candidates.items():
        hits = _candle_hits(candle_rows.get(sym, {}))
        bias = _candle_bias(hits)
        candle_score = max(0, min(100, 50 + (bias["bull_points"] - bias["bear_points"]) * 15))

        f = fund_rows.get(sym, {})
        pe = f.get("price_earnings_ttm")
        mc = f.get("market_cap_basic") or 0
        fund_score = 50.0
        fund_notes = []
        if pe and 0 < pe <= 15:
            fund_score += 25; fund_notes.append(f"P/E {pe:.1f} vùng hợp lý")
        elif pe and 15 < pe <= 25:
            fund_score += 5; fund_notes.append(f"P/E {pe:.1f} hơi cao")
        elif pe and pe > 25:
            fund_score -= 15; fund_notes.append(f"P/E {pe:.1f} rất cao")
        elif pe is not None and pe <= 0:
            fund_score -= 25; fund_notes.append("EPS âm")
        if mc >= 5e12:
            fund_score += 15; fund_notes.append("vốn hóa lớn (>5.000 tỷ)")
        elif mc and mc < 1e12:
            fund_score -= 15; fund_notes.append("vốn hóa nhỏ (<1.000 tỷ) — rủi ro thanh khoản")
        rsi = c.get("RSI")
        if rsi and rsi > 75:
            fund_score -= 10; fund_notes.append(f"RSI {rsi:.0f} quá mua")
        fund_score = max(0, min(100, fund_score))

        composite = (0.45 * c["best_setup_score"] + 0.30 * candle_score + 0.25 * fund_score) * mult
        suggestions.append({
            "symbol": sym,
            "close": c.get("close"),
            "change_pct": c.get("change_pct"),
            "composite_score": round(composite),
            "score_breakdown": {
                "setup_ky_thuat": c["best_setup_score"],
                "mo_hinh_nen": round(candle_score),
                "co_ban": round(fund_score),
                "he_so_che_do_thi_truong": mult,
            },
            "setups": c["setups"],
            "candle_patterns": [h["name_vi"] for h in hits] or ["(không có mô hình nến hôm nay)"],
            "candle_bias": bias["bias"],
            "fund_notes": fund_notes,
            "sector": f.get("sector"),
            "news_check": "CHƯA KIỂM TRA — bắt buộc chạy market-researcher (tin VN + thế giới) trước khi hành động",
            "next_step": f"vn_trade_plan(symbol='{sym.split(':')[-1]}', exchange='{ex}', capital_vnd={capital_vnd:.0f}, risk_pct={risk_pct})",
        })

    suggestions.sort(key=lambda s: s["composite_score"], reverse=True)
    flags = {"risk_on": "🟢", "neutral": "🟡", "risk_off": "🔴", "unknown": "⚪"}
    return {
        "market": "vietnam",
        "exchange": ex.upper(),
        "session": session_phase(),
        "regime": {**regime, "flag": flags[regime.get("regime", "unknown")]},
        "suggestions": suggestions[: max(1, limit)],
        "methodology": "điểm = 45% setup kỹ thuật + 30% mô hình nến + 25% cơ bản, nhân hệ số chế độ thị trường; tin tức do agent bổ sung",
        **_prediction_disclaimer(),
    }
