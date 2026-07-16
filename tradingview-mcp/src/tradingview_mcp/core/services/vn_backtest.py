"""
Backtest engine chuẩn thị trường chứng khoán Việt Nam (HOSE/HNX/UPCOM).

MÔ PHỎNG TRUNG THỰC các ràng buộc VN mà backtest "sách vở" bỏ qua:
  * Tín hiệu tính tại GIÁ ĐÓNG CỬA → vào lệnh tại GIÁ MỞ CỬA phiên kế tiếp
    (không nhìn trước / no look-ahead).
  * Bỏ lệnh nếu mở cửa gap > +3% so với giá tín hiệu (kỷ luật không mua đuổi,
    RISK.md mục 4) hoặc mở cửa kịch trần.
  * T+2.5: cổ phiếu về tài khoản chiều T+2 → KHÔNG thể thoát trước khi
    nắm giữ tối thiểu 2 phiên; stop bị chạm trong thời gian chờ sẽ thoát
    tại phiên sớm nhất được phép (ghi lý do "tplus_stop").
  * Nằm sàn mất thanh khoản: nếu phiên chạm stop mà giá đóng ≈ sàn thì coi
    như KHÔNG khớp (dư bán sàn) — treo lệnh sang phiên sau, khớp tại giá mở
    cửa phiên thoát được (lý do "floor_delayed_stop"). Đây là nguồn trượt giá
    lớn nhất của thị trường VN.
  * Phí giao dịch 2 chiều + thuế bán 0.1%; khối lượng bội số lô 100;
    sizing rủi ro cố định %NAV theo RISK.md.

Nguồn dữ liệu lịch sử (pluggable, KHÔNG bắt buộc khi import):
  * CSV: data/history/<SYMBOL>.csv với cột date,open,high,low,close,volume
  * vnstock (pip install vnstock) — tự dùng nếu đã cài.

Chỉ dùng cho NGHIÊN CỨU: kết quả quá khứ không bảo đảm tương lai; engine
này không đặt lệnh và không kết nối tài khoản nào.
"""
from __future__ import annotations

import csv
import math
import os
from typing import Any, Callable, Dict, List, Optional

from tradingview_mcp.core.services.vietnam_service import (
    PRICE_BANDS,
    round_to_tick,
)

Candle = Dict[str, float]

FEE_SIDE_DEFAULT = 0.0015   # 0.15%/chiều (phí môi giới phổ biến)
SELL_TAX = 0.001            # 0.1% thuế bán
MIN_HOLD_SESSIONS = 2       # T+2.5: sớm nhất thoát ở phiên thứ 2 sau ngày mua
WARMUP = 60                 # số nến khởi động chỉ báo


# ─── Chỉ báo (stdlib, trả list cùng độ dài, None khi chưa đủ dữ liệu) ─────────

def _ema(vals: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(vals)
    if len(vals) < n:
        return out
    k = 2.0 / (n + 1)
    sma = sum(vals[:n]) / n
    out[n - 1] = sma
    prev = sma
    for i in range(n, len(vals)):
        prev = vals[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def _sma(vals: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _atr(candles: List[Candle], n: int = 14) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(candles)
    trs: List[float] = []
    for i, c in enumerate(candles):
        if i == 0:
            trs.append(c["high"] - c["low"])
        else:
            pc = candles[i - 1]["close"]
            trs.append(max(c["high"] - c["low"], abs(c["high"] - pc), abs(c["low"] - pc)))
        if i == n - 1:
            out[i] = sum(trs) / n
        elif i >= n:
            out[i] = (out[i - 1] * (n - 1) + trs[i]) / n  # Wilder smoothing
    return out


def _rolling_max_prev(vals: List[float], n: int) -> List[Optional[float]]:
    """Max của n giá trị TRƯỚC i (không gồm i) — dùng cho đỉnh nền breakout."""
    out: List[Optional[float]] = [None] * len(vals)
    for i in range(len(vals)):
        if i >= n:
            out[i] = max(vals[i - n:i])
    return out


# ─── Nạp dữ liệu lịch sử ──────────────────────────────────────────────────────

def load_history_csv(symbol: str, csv_dir: str) -> List[Candle]:
    """CSV cột: date,open,high,low,close,volume (chấp nhận hoa/thường)."""
    path = os.path.join(csv_dir, f"{symbol.upper().split(':')[-1]}.csv")
    if not os.path.exists(path):
        return []
    rows: List[Candle] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): v for k, v in r.items() if k}
            try:
                rows.append({
                    "date": r.get("date") or r.get("time") or "",
                    "open": float(r["open"]), "high": float(r["high"]),
                    "low": float(r["low"]), "close": float(r["close"]),
                    "volume": float(r.get("volume") or 0),
                })
            except (KeyError, TypeError, ValueError):
                continue
    rows.sort(key=lambda x: x["date"])
    return rows


def load_history_vnstock(symbol: str, start: str, end: Optional[str] = None) -> List[Candle]:
    """Lấy lịch sử ngày qua thư viện vnstock (nếu đã cài). Trả [] khi lỗi.

    Ưu tiên API mới (vnstock ≥ 4: vnstock.api.quote.Quote), fallback API cũ.
    Mọi banner/quảng cáo của vnstock bị chặn bằng redirect stdout/stderr
    để không làm bẩn báo cáo backtest.
    """
    try:
        import contextlib
        import datetime as _dt
        import io
        end = end or _dt.date.today().isoformat()
        sym = symbol.upper().split(":")[-1]
        _sink = io.StringIO()
        df = None
        with contextlib.redirect_stdout(_sink), contextlib.redirect_stderr(_sink):
            try:  # API mới (vnstock >= 4.x)
                from vnstock.api.quote import Quote  # type: ignore
                df = Quote(symbol=sym, source="VCI").history(
                    start=start, end=end, interval="1D")
            except Exception:  # fallback API cũ (vnstock 3.x)
                from vnstock import Vnstock  # type: ignore
                df = Vnstock().stock(symbol=sym, source="VCI").quote.history(
                    start=start, end=end, interval="1D")
        if df is None:
            return []
        rows: List[Candle] = []
        for _, r in df.iterrows():
            rows.append({
                "date": str(r.get("time") or r.get("date") or "")[:10],
                "open": float(r["open"]), "high": float(r["high"]),
                "low": float(r["low"]), "close": float(r["close"]),
                "volume": float(r.get("volume") or 0),
            })
        # vnstock giá đơn vị nghìn đồng ở một số nguồn — chuẩn hóa về VND nếu cần
        if rows and rows[-1]["close"] < 500:
            for c in rows:
                for k in ("open", "high", "low", "close"):
                    c[k] *= 1000.0
        rows.sort(key=lambda x: x["date"])
        return rows
    except Exception:
        return []


def load_history(symbol: str, start: str = "2022-01-01", end: Optional[str] = None,
                 source: str = "auto", csv_dir: Optional[str] = None) -> List[Candle]:
    csv_dir = csv_dir or os.environ.get("VN_HISTORY_DIR") or os.path.join("data", "history")
    if source in ("auto", "vnstock"):
        rows = load_history_vnstock(symbol, start, end)
        if rows or source == "vnstock":
            return rows
    return load_history_csv(symbol, csv_dir)


# ─── Tín hiệu chiến lược (tính tại nến i, dùng dữ liệu ≤ i) ──────────────────

def _make_signals(candles: List[Candle]) -> Dict[str, Any]:
    closes = [c["close"] for c in candles]
    vols = [c["volume"] for c in candles]
    ctx = {
        "ema20": _ema(closes, 20),
        "ema50": _ema(closes, 50),
        "vol_sma20": _sma(vols, 20),
        "hh40": _rolling_max_prev([c["high"] for c in candles], 40),
        "atr": _atr(candles, 14),
    }
    return ctx


def sig_breakout(candles: List[Candle], i: int, ctx: Dict) -> bool:
    c = candles[i]
    hh, vma = ctx["hh40"][i], ctx["vol_sma20"][i]
    e20, e50 = ctx["ema20"][i], ctx["ema50"][i]
    if None in (hh, vma, e20, e50) or vma <= 0:
        return False
    return (c["close"] > hh                       # phá đỉnh 40 phiên
            and c["volume"] >= 1.5 * vma          # khối lượng xác nhận
            and c["close"] > e20 > e50)           # cấu trúc tăng


def sig_pullback(candles: List[Candle], i: int, ctx: Dict) -> bool:
    if i < 1:
        return False
    c, prev = candles[i], candles[i - 1]
    e20, e50, vma = ctx["ema20"][i], ctx["ema50"][i], ctx["vol_sma20"][i]
    if None in (e20, e50, vma):
        return False
    touched = c["low"] <= e20 * 1.02              # chạm/về sát EMA20
    return (e20 > e50 and touched
            and c["close"] > c["open"]            # nến kích hoạt xanh
            and c["close"] > prev["high"]         # vượt đỉnh nến trước
            and c["volume"] >= 0.8 * vma)


def sig_candle(candles: List[Candle], i: int, ctx: Dict) -> bool:
    """Đảo chiều nến: búa rút chân hoặc nhấn chìm tăng sau ≥3 phiên giảm,
    tại vùng EMA20 (mua nhịp chỉnh theo mô hình nến)."""
    if i < 4:
        return False
    c, p = candles[i], candles[i - 1]
    e20 = ctx["ema20"][i]
    if e20 is None:
        return False
    three_red = all(candles[j]["close"] < candles[j]["open"] for j in (i - 3, i - 2, i - 1))
    rng = c["high"] - c["low"]
    if rng <= 0:
        return False
    lower_shadow = (min(c["open"], c["close"]) - c["low"]) / rng
    hammer = lower_shadow >= 0.55 and c["close"] >= c["open"]
    engulf = (c["close"] > c["open"] and p["close"] < p["open"]
              and c["close"] >= p["open"] and c["open"] <= p["close"])
    near_support = c["low"] <= e20 * 1.03
    return three_red and near_support and (hammer or engulf)


STRATEGIES: Dict[str, Callable] = {
    "breakout": sig_breakout,
    "pullback": sig_pullback,
    "candle": sig_candle,
}


# ─── Engine ───────────────────────────────────────────────────────────────────

def _floor_price(prev_close: float, exchange: str) -> float:
    band = PRICE_BANDS.get(exchange, 0.07)
    return round_to_tick(prev_close * (1 - band), exchange, "up")


def _ceiling_price(prev_close: float, exchange: str) -> float:
    band = PRICE_BANDS.get(exchange, 0.07)
    return round_to_tick(prev_close * (1 + band), exchange, "down")


def _is_floor_locked(c: Candle, prev_close: float, exchange: str) -> bool:
    """Phiên 'nằm sàn': đóng cửa ≈ giá sàn → giả định lệnh bán không khớp."""
    fl = _floor_price(prev_close, exchange)
    return fl > 0 and c["close"] <= fl * 1.0005


def run_backtest(
    candles: List[Candle],
    strategy: str = "breakout",
    exchange: str = "hose",
    capital_vnd: float = 100_000_000,
    risk_pct: float = 1.0,
    fee_side: float = FEE_SIDE_DEFAULT,
    atr_stop_mult: float = 1.5,
    target_atr_mult: float = 2.0,
    time_stop_sessions: int = 10,
    symbol: str = "?",
) -> Dict[str, Any]:
    """Chạy backtest một mã. Trả metrics + danh sách giao dịch mô phỏng."""
    ex = (exchange or "hose").lower()
    sig_fn = STRATEGIES.get(strategy)
    if sig_fn is None:
        return {"error": f"Chiến lược '{strategy}' không tồn tại. Dùng: {', '.join(STRATEGIES)}"}
    if len(candles) < WARMUP + 5:
        return {"error": f"Cần ≥ {WARMUP + 5} nến, hiện có {len(candles)}."}

    ctx = _make_signals(candles)
    trades: List[Dict[str, Any]] = []
    pos: Optional[Dict[str, Any]] = None
    pending_exit_reason: Optional[str] = None
    floor_locked_events = 0

    def _exit(i: int, px: float, reason: str):
        nonlocal pos, pending_exit_reason
        px = max(px, 0.0)
        qty = pos["qty"]
        buy_cost = pos["entry"] * qty * (1 + fee_side)
        sell_net = px * qty * (1 - fee_side - SELL_TAX)
        pnl = sell_net - buy_cost
        risk = (pos["entry"] - pos["stop"]) * qty or 1.0
        trades.append({
            "symbol": symbol,
            "entry_date": pos["entry_date"], "exit_date": candles[i]["date"],
            "entry": round(pos["entry"], 0), "exit": round(px, 0),
            "stop": round(pos["stop"], 0), "target": round(pos["target"], 0),
            "qty": qty, "held_sessions": i - pos["entry_i"],
            "pnl_vnd": round(pnl), "r_multiple": round(pnl / risk, 2),
            "reason": reason,
        })
        pos = None
        pending_exit_reason = None

    i = WARMUP
    n = len(candles)
    while i < n:
        c = candles[i]
        prev_close = candles[i - 1]["close"]

        if pos is not None:
            held = i - pos["entry_i"]
            can_exit = held >= MIN_HOLD_SESSIONS
            locked = _is_floor_locked(c, prev_close, ex)

            if can_exit:
                if pending_exit_reason:
                    if locked:
                        floor_locked_events += 1          # vẫn nằm sàn — chờ tiếp
                        pending_exit_reason = "floor_delayed_stop"  # trễ do sàn
                    else:
                        _exit(i, c["open"], pending_exit_reason)
                elif c["low"] <= pos["stop"]:
                    if locked:
                        floor_locked_events += 1
                        pending_exit_reason = "floor_delayed_stop"
                    else:
                        px = min(c["open"], pos["stop"]) if c["open"] < pos["stop"] else pos["stop"]
                        _exit(i, px, "stop")
                elif c["high"] >= pos["target"]:
                    px = max(c["open"], pos["target"]) if c["open"] > pos["target"] else pos["target"]
                    _exit(i, px, "target")
                elif held >= time_stop_sessions:
                    _exit(i, c["close"], "time_stop")
            else:
                # T+2.5: chưa được bán — stop chạm trong lúc chờ thì xếp hàng thoát
                if c["low"] <= pos["stop"] and pending_exit_reason is None:
                    pending_exit_reason = "tplus_stop"

        if pos is None and i < n - 1 and sig_fn(candles, i, ctx):
            atr = ctx["atr"][i]
            if atr and atr > 0:
                nxt = candles[i + 1]
                entry = nxt["open"]
                gap_ok = entry <= c["close"] * 1.03
                not_ceiling = entry < _ceiling_price(c["close"], ex) * 0.999
                if entry > 0 and gap_ok and not_ceiling:
                    stop_atr = entry - atr_stop_mult * atr
                    stop_hard = entry * 0.93                     # dừng lỗ cứng -7%
                    stop = round_to_tick(max(stop_atr, stop_hard), ex, "down")
                    target = round_to_tick(entry + target_atr_mult * atr, ex, "down")
                    if stop < entry:
                        risk_amount = capital_vnd * risk_pct / 100.0
                        qty = int((risk_amount / (entry - stop)) // 100) * 100
                        if qty > 0:
                            pos = {
                                "entry_i": i + 1, "entry_date": nxt["date"],
                                "entry": entry, "stop": stop, "target": target,
                                "qty": qty,
                            }
                            i += 1  # phiên i+1 là phiên vào lệnh, xử lý thoát từ phiên sau
        i += 1

    if pos is not None:  # đóng vị thế cuối kỳ theo giá đóng cửa
        _exit(n - 1, candles[-1]["close"], "end_of_data")

    # ── Metrics ──
    wins = [t for t in trades if t["pnl_vnd"] > 0]
    losses = [t for t in trades if t["pnl_vnd"] <= 0]
    gross_win = sum(t["pnl_vnd"] for t in wins)
    gross_loss = -sum(t["pnl_vnd"] for t in losses)
    equity, peak, max_dd = capital_vnd, capital_vnd, 0.0
    for t in trades:
        equity += t["pnl_vnd"]
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak * 100 if peak else 0)
    total_pnl = sum(t["pnl_vnd"] for t in trades)

    return {
        "symbol": symbol,
        "strategy": strategy,
        "exchange": ex.upper(),
        "candles": len(candles),
        "period": f"{candles[0]['date']} → {candles[-1]['date']}",
        "metrics": {
            "trades": len(trades),
            "win_rate_pct": round(len(wins) / len(trades) * 100, 1) if trades else None,
            "total_pnl_vnd": round(total_pnl),
            "return_on_capital_pct": round(total_pnl / capital_vnd * 100, 2),
            "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else None,
            "expectancy_r": round(sum(t["r_multiple"] for t in trades) / len(trades), 2) if trades else None,
            "avg_hold_sessions": round(sum(t["held_sessions"] for t in trades) / len(trades), 1) if trades else None,
            "max_drawdown_pct": round(max_dd, 2),
            "floor_locked_events": floor_locked_events,
            "exits_by_reason": {r: sum(1 for t in trades if t["reason"] == r)
                                for r in sorted({t["reason"] for t in trades})},
        },
        "costs": {"fee_per_side": fee_side, "sell_tax": SELL_TAX},
        "vn_realism": [
            "Vào lệnh giá mở cửa T+1 sau tín hiệu; bỏ lệnh nếu gap >3% hoặc mở kịch trần",
            f"Khóa T+2.5: giữ tối thiểu {MIN_HOLD_SESSIONS} phiên mới được bán",
            "Nằm sàn → stop không khớp, thoát trễ giá mở phiên sau (floor_delayed_stop)",
            "Đã trừ phí 2 chiều + thuế bán 0.1%; khối lượng lô 100",
        ],
        "trades_tail": trades[-10:],
        "mode": "research_only",
        "note": "Kết quả quá khứ không bảo đảm tương lai. Engine không đặt lệnh.",
    }


def backtest_portfolio(
    symbols: List[str],
    strategy: str = "breakout",
    start: str = "2022-01-01",
    exchange: str = "hose",
    source: str = "auto",
    csv_dir: Optional[str] = None,
    **kwargs,
) -> Dict[str, Any]:
    """Backtest nhiều mã và tổng hợp. Mã thiếu dữ liệu được liệt kê riêng."""
    results, skipped = [], []
    for sym in symbols[:20]:
        candles = load_history(sym, start=start, source=source, csv_dir=csv_dir)
        if len(candles) < WARMUP + 5:
            skipped.append({"symbol": sym, "candles": len(candles)})
            continue
        r = run_backtest(candles, strategy=strategy, exchange=exchange, symbol=sym.upper(), **kwargs)
        if not r.get("error"):
            results.append(r)
    if not results:
        return {
            "error": "Không có dữ liệu lịch sử cho mã nào.",
            "hint": "Cài `pip install vnstock` (nguồn VCI) hoặc đặt CSV vào data/history/<MÃ>.csv "
                    "(cột date,open,high,low,close,volume).",
            "skipped": skipped,
        }
    all_trades = [t for r in results for t in r["trades_tail"]]  # tail chỉ để xem
    agg = {
        "trades": sum(r["metrics"]["trades"] for r in results),
        "avg_win_rate_pct": round(sum(r["metrics"]["win_rate_pct"] or 0 for r in results) / len(results), 1),
        "total_pnl_vnd": sum(r["metrics"]["total_pnl_vnd"] for r in results),
        "avg_expectancy_r": round(sum(r["metrics"]["expectancy_r"] or 0 for r in results) / len(results), 2),
        "floor_locked_events": sum(r["metrics"]["floor_locked_events"] for r in results),
        "best": max(results, key=lambda r: r["metrics"]["total_pnl_vnd"])["symbol"],
        "worst": min(results, key=lambda r: r["metrics"]["total_pnl_vnd"])["symbol"],
    }
    return {
        "strategy": strategy, "start": start, "symbols_tested": len(results),
        "aggregate": agg,
        "per_symbol": [{"symbol": r["symbol"], **r["metrics"]} for r in results],
        "skipped": skipped,
        "sample_trades": all_trades[-10:],
        "mode": "research_only",
    }
