"""
Từ điển mô hình nến đa-nến trên dữ liệu OHLC lịch sử + thống kê dự báo.

Nguồn kiến thức: "Từ điển 30 mô hình nến phổ biến" (DSC — dsc.com.vn) đối
chiếu chuẩn Nison; hiệu chỉnh cho thị trường VN (gap hiếm → dung sai gap,
mô hình cần bối cảnh xu hướng được kiểm tra bằng 5 phiên trước đó).

Giá trị cốt lõi: `pattern_forward_stats()` — đo TRÊN LỊCH SỬ CHÍNH MÃ ĐÓ:
sau mỗi lần mô hình xuất hiện, N phiên sau giá đi đâu (tỷ lệ đúng hướng +
lợi nhuận bình quân). Dùng số liệu này làm trọng số dự đoán thay vì niềm tin.

CHỈ NGHIÊN CỨU/DỰ ĐOÁN — không đặt lệnh; quá khứ không bảo đảm tương lai.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

Candle = Dict[str, float]

# ─── Tiện ích hình thái ───────────────────────────────────────────────────────

def _body(c: Candle) -> float:
    return abs(c["close"] - c["open"])

def _rng(c: Candle) -> float:
    return max(c["high"] - c["low"], 1e-9)

def _upper(c: Candle) -> float:
    return c["high"] - max(c["open"], c["close"])

def _lower(c: Candle) -> float:
    return min(c["open"], c["close"]) - c["low"]

def _green(c: Candle) -> bool:
    return c["close"] > c["open"]

def _red(c: Candle) -> bool:
    return c["close"] < c["open"]

def _long_body(c: Candle) -> bool:
    return _body(c) / _rng(c) >= 0.6

def _small_body(c: Candle) -> bool:
    return _body(c) / _rng(c) <= 0.3

def _doji(c: Candle) -> bool:
    return _body(c) / _rng(c) <= 0.1

def _mid(c: Candle) -> float:
    return (c["open"] + c["close"]) / 2.0


def _downtrend(cs: List[Candle], i: int, look: int = 5) -> bool:
    return i >= look and cs[i - 1]["close"] < cs[i - look]["close"]

def _uptrend(cs: List[Candle], i: int, look: int = 5) -> bool:
    return i >= look and cs[i - 1]["close"] > cs[i - look]["close"]


# ─── Bộ nhận diện (mỗi hàm: (candles, i) -> bool, xét nến kết thúc tại i) ─────

def hammer(cs, i):
    c = cs[i]
    return (_downtrend(cs, i) and _lower(c) >= 2 * _body(c)
            and _upper(c) <= 0.15 * _rng(c) and _body(c) / _rng(c) <= 0.35)

def hanging_man(cs, i):
    c = cs[i]
    return (_uptrend(cs, i) and _lower(c) >= 2 * _body(c)
            and _upper(c) <= 0.15 * _rng(c) and _body(c) / _rng(c) <= 0.35)

def inverted_hammer(cs, i):
    c = cs[i]
    return (_downtrend(cs, i) and _upper(c) >= 2 * _body(c)
            and _lower(c) <= 0.15 * _rng(c) and _body(c) / _rng(c) <= 0.35)

def shooting_star(cs, i):
    c = cs[i]
    return (_uptrend(cs, i) and _upper(c) >= 2 * _body(c)
            and _lower(c) <= 0.15 * _rng(c) and _body(c) / _rng(c) <= 0.35)

def doji(cs, i):
    return _doji(cs[i])

def dragonfly_doji(cs, i):
    c = cs[i]
    return _doji(c) and _lower(c) >= 0.6 * _rng(c) and _upper(c) <= 0.1 * _rng(c)

def gravestone_doji(cs, i):
    c = cs[i]
    return _doji(c) and _upper(c) >= 0.6 * _rng(c) and _lower(c) <= 0.1 * _rng(c)

def long_legged_doji(cs, i):
    c = cs[i]
    return _doji(c) and _upper(c) >= 0.3 * _rng(c) and _lower(c) >= 0.3 * _rng(c)

def marubozu_bull(cs, i):
    c = cs[i]
    return _green(c) and _body(c) / _rng(c) >= 0.9

def marubozu_bear(cs, i):
    c = cs[i]
    return _red(c) and _body(c) / _rng(c) >= 0.9

def spinning_top(cs, i):
    c = cs[i]
    return (0.1 < _body(c) / _rng(c) <= 0.3
            and _upper(c) > _body(c) and _lower(c) > _body(c))

def bullish_engulfing(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    return (_red(p) and _green(c)
            and c["close"] >= p["open"] and c["open"] <= p["close"]
            and _body(c) > _body(p))

def bearish_engulfing(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    return (_green(p) and _red(c)
            and c["open"] >= p["close"] and c["close"] <= p["open"]
            and _body(c) > _body(p))

def piercing_line(cs, i):
    if i < 1 or not _downtrend(cs, i):
        return False
    p, c = cs[i - 1], cs[i]
    return (_red(p) and _long_body(p) and _green(c)
            and c["open"] < p["close"]                      # mở dưới đóng cửa nến đen
            and _mid(p) < c["close"] < p["open"])           # đóng trên trung điểm, chưa nhấn chìm

def dark_cloud_cover(cs, i):
    if i < 1 or not _uptrend(cs, i):
        return False
    p, c = cs[i - 1], cs[i]
    return (_green(p) and _long_body(p) and _red(c)
            and c["open"] > p["close"]
            and p["open"] < c["close"] < _mid(p))

def harami_bull(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    return (_red(p) and _long_body(p) and _green(c)
            and max(c["open"], c["close"]) <= p["open"]
            and min(c["open"], c["close"]) >= p["close"])

def harami_bear(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    return (_green(p) and _long_body(p) and _red(c)
            and max(c["open"], c["close"]) <= p["close"]
            and min(c["open"], c["close"]) >= p["open"])

def harami_cross_bull(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    lo, hi = min(p["open"], p["close"]), max(p["open"], p["close"])
    return _red(p) and _long_body(p) and _doji(c) and lo <= c["open"] <= hi and lo <= c["close"] <= hi

def harami_cross_bear(cs, i):
    if i < 1:
        return False
    p, c = cs[i - 1], cs[i]
    lo, hi = min(p["open"], p["close"]), max(p["open"], p["close"])
    return _green(p) and _long_body(p) and _doji(c) and lo <= c["open"] <= hi and lo <= c["close"] <= hi

def morning_star(cs, i):
    if i < 2 or not _downtrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_red(a) and _long_body(a) and _small_body(b)
            and _green(c) and c["close"] > _mid(a))

def morning_doji_star(cs, i):
    if i < 2:
        return False
    return morning_star(cs, i) and _doji(cs[i - 1])

def evening_star(cs, i):
    if i < 2 or not _uptrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_green(a) and _long_body(a) and _small_body(b)
            and _red(c) and c["close"] < _mid(a))

def three_white_soldiers(cs, i):
    if i < 2:
        return False
    x, y, z = cs[i - 2], cs[i - 1], cs[i]
    return all(_green(k) and _long_body(k) and _upper(k) <= 0.25 * _rng(k)
               for k in (x, y, z)) and y["close"] > x["close"] and z["close"] > y["close"]

def three_black_crows(cs, i):
    if i < 2:
        return False
    x, y, z = cs[i - 2], cs[i - 1], cs[i]
    return all(_red(k) and _long_body(k) and _lower(k) <= 0.25 * _rng(k)
               for k in (x, y, z)) and y["close"] < x["close"] and z["close"] < y["close"]

def abandoned_baby_bull(cs, i):
    if i < 2 or not _downtrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_red(a) and _doji(b) and _green(c)
            and b["high"] < a["low"] and b["high"] < c["low"])   # gap 2 phía — hiếm ở VN

def abandoned_baby_bear(cs, i):
    if i < 2 or not _uptrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_green(a) and _doji(b) and _red(c)
            and b["low"] > a["high"] and b["low"] > c["high"])

def stick_sandwich(cs, i):
    if i < 2 or not _downtrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_red(a) and _green(b) and _red(c)
            and abs(c["close"] - a["close"]) / max(a["close"], 1e-9) <= 0.005)

def upside_gap_two_crows(cs, i):
    if i < 2 or not _uptrend(cs, i - 1):
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    return (_green(a) and _red(b) and _red(c)
            and min(b["open"], b["close"]) > a["close"]          # gap lên
            and c["open"] > b["open"] and c["close"] < b["close"]
            and c["close"] > a["close"])

def upside_tasuki_gap(cs, i):
    if i < 2:
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    gap_lo, gap_hi = a["high"], b["low"]
    return (_green(a) and _green(b) and gap_hi > gap_lo          # gap tăng thật
            and _red(c) and b["open"] < c["open"]
            and gap_lo < c["close"] < gap_hi)                    # lấp một phần, không đóng hết gap

def downside_tasuki_gap(cs, i):
    if i < 2:
        return False
    a, b, c = cs[i - 2], cs[i - 1], cs[i]
    gap_hi, gap_lo = a["low"], b["high"]
    return (_red(a) and _red(b) and gap_lo < gap_hi
            and _green(c) and c["open"] < b["open"]
            and gap_lo < c["close"] < gap_hi)

def rising_three_methods(cs, i):
    if i < 4:
        return False
    a, m1, m2, m3, e = cs[i - 4], cs[i - 3], cs[i - 2], cs[i - 1], cs[i]
    smalls = all(_small_body(m) and m["low"] >= a["low"] and m["high"] <= a["high"] * 1.005
                 for m in (m1, m2, m3))
    return (_green(a) and _long_body(a) and smalls
            and _green(e) and _long_body(e) and e["close"] > a["close"])

def falling_three_methods(cs, i):
    if i < 4:
        return False
    a, m1, m2, m3, e = cs[i - 4], cs[i - 3], cs[i - 2], cs[i - 1], cs[i]
    smalls = all(_small_body(m) and m["high"] <= a["high"] and m["low"] >= a["low"] * 0.995
                 for m in (m1, m2, m3))
    return (_red(a) and _long_body(a) and smalls
            and _red(e) and _long_body(e) and e["close"] < a["close"])


# ─── Sổ đăng ký mô hình: key → (hàm, hướng, số nến, tên tiếng Việt) ──────────
# side: "bull" (đảo chiều/tiếp diễn tăng) · "bear" · "neutral"

PATTERNS: Dict[str, Tuple[Callable, str, int, str]] = {
    "hammer":                (hammer, "bull", 1, "Búa"),
    "inverted_hammer":       (inverted_hammer, "bull", 1, "Búa ngược"),
    "dragonfly_doji":        (dragonfly_doji, "bull", 1, "Doji chuồn chuồn"),
    "bullish_engulfing":     (bullish_engulfing, "bull", 2, "Nhấn chìm tăng"),
    "piercing_line":         (piercing_line, "bull", 2, "Đường xuyên"),
    "harami_bull":           (harami_bull, "bull", 2, "Harami tăng"),
    "harami_cross_bull":     (harami_cross_bull, "bull", 2, "Harami chữ thập tăng"),
    "morning_star":          (morning_star, "bull", 3, "Sao Mai"),
    "morning_doji_star":     (morning_doji_star, "bull", 3, "Sao Mai Doji"),
    "three_white_soldiers":  (three_white_soldiers, "bull", 3, "Ba chàng lính trắng"),
    "abandoned_baby_bull":   (abandoned_baby_bull, "bull", 3, "Em bé bị bỏ rơi (tăng)"),
    "stick_sandwich":        (stick_sandwich, "bull", 3, "Stick Sandwich"),
    "upside_tasuki_gap":     (upside_tasuki_gap, "bull", 3, "GAP Tasuki tăng"),
    "rising_three_methods":  (rising_three_methods, "bull", 5, "Tăng 3 bước"),
    "marubozu_bull":         (marubozu_bull, "bull", 1, "Marubozu trắng"),
    "hanging_man":           (hanging_man, "bear", 1, "Người treo cổ"),
    "shooting_star":         (shooting_star, "bear", 1, "Sao băng"),
    "gravestone_doji":       (gravestone_doji, "bear", 1, "Doji bia mộ"),
    "bearish_engulfing":     (bearish_engulfing, "bear", 2, "Nhấn chìm giảm"),
    "dark_cloud_cover":      (dark_cloud_cover, "bear", 2, "Mây đen che phủ"),
    "harami_bear":           (harami_bear, "bear", 2, "Harami giảm"),
    "harami_cross_bear":     (harami_cross_bear, "bear", 2, "Harami chữ thập giảm"),
    "evening_star":          (evening_star, "bear", 3, "Sao Hôm"),
    "three_black_crows":     (three_black_crows, "bear", 3, "Ba con quạ đen"),
    "abandoned_baby_bear":   (abandoned_baby_bear, "bear", 3, "Em bé bị bỏ rơi (giảm)"),
    "upside_gap_two_crows":  (upside_gap_two_crows, "bear", 3, "Gap tăng hai quạ đen"),
    "downside_tasuki_gap":   (downside_tasuki_gap, "bear", 3, "GAP Tasuki giảm"),
    "falling_three_methods": (falling_three_methods, "bear", 5, "Giảm 3 bước"),
    "marubozu_bear":         (marubozu_bear, "bear", 1, "Marubozu đen"),
    "doji":                  (doji, "neutral", 1, "Doji"),
    "long_legged_doji":      (long_legged_doji, "neutral", 1, "Doji chân dài"),
    "spinning_top":          (spinning_top, "neutral", 1, "Con xoay"),
}


def detect_at(candles: List[Candle], i: int) -> List[str]:
    """Mọi mô hình kết thúc tại nến i. Doji bị nuốt bởi biến thể đặc hiệu hơn."""
    hits = [k for k, (fn, *_r) in PATTERNS.items() if fn(candles, i)]
    if any(h in hits for h in ("dragonfly_doji", "gravestone_doji", "long_legged_doji",
                               "harami_cross_bull", "harami_cross_bear", "morning_doji_star")):
        hits = [h for h in hits if h != "doji"]
    return hits


def detect_all(candles: List[Candle], warmup: int = 10) -> List[Tuple[int, str]]:
    out: List[Tuple[int, str]] = []
    for i in range(warmup, len(candles)):
        for k in detect_at(candles, i):
            out.append((i, k))
    return out


def pattern_forward_stats(
    candles: List[Candle],
    horizons: Tuple[int, ...] = (3, 5, 10),
    warmup: int = 10,
) -> Dict[str, Any]:
    """Thống kê: sau mỗi lần mô hình xuất hiện, N phiên sau giá đi đâu.

    - hit_rate: % lần giá đi ĐÚNG HƯỚNG mô hình (bull → tăng, bear → giảm;
      neutral → thống kê |biến động| và tỷ lệ tăng để tham khảo).
    - avg_ret_pct: lợi nhuận bình quân (close[i+N]/close[i] - 1).
    n < 10 lần xuất hiện → gắn nhãn "mẫu nhỏ, chưa đủ tin cậy".
    """
    occ = detect_all(candles, warmup)
    stats: Dict[str, Any] = {}
    for i, key in occ:
        fn, side, nbars, vi = PATTERNS[key]
        rec = stats.setdefault(key, {
            "name_vi": vi, "side": side, "bars": nbars, "count": 0,
            "horizons": {h: {"n": 0, "hits": 0, "sum_ret": 0.0} for h in horizons},
        })
        rec["count"] += 1
        base = candles[i]["close"]
        if not base:
            continue
        for h in horizons:
            j = i + h
            if j >= len(candles):
                continue
            ret = candles[j]["close"] / base - 1.0
            hh = rec["horizons"][h]
            hh["n"] += 1
            hh["sum_ret"] += ret
            if side == "bull":
                hh["hits"] += ret > 0
            elif side == "bear":
                hh["hits"] += ret < 0
            else:
                hh["hits"] += ret > 0  # neutral: báo tỷ lệ tăng để tham khảo

    out: Dict[str, Any] = {}
    for key, rec in stats.items():
        hz = {}
        for h, v in rec["horizons"].items():
            if v["n"] == 0:
                continue
            hz[f"{h}p"] = {
                "n": v["n"],
                "hit_rate_pct": round(v["hits"] / v["n"] * 100, 1),
                "avg_ret_pct": round(v["sum_ret"] / v["n"] * 100, 2),
            }
        out[key] = {
            "name_vi": rec["name_vi"], "side": rec["side"], "bars": rec["bars"],
            "count": rec["count"], "reliability": "ổn" if rec["count"] >= 10 else "mẫu nhỏ — tham khảo",
            "forward": hz,
        }
    return dict(sorted(out.items(), key=lambda kv: kv[1]["count"], reverse=True))


def analyze_symbol_patterns(
    candles: List[Candle],
    horizons: Tuple[int, ...] = (3, 5, 10),
) -> Dict[str, Any]:
    """Gói đầy đủ cho 1 mã: thống kê lịch sử + mô hình ĐANG ACTIVE ở nến cuối,
    kèm chính số liệu quá khứ của mô hình đó trên chính mã đó → dự đoán có
    bằng chứng ("evidence-based") thay vì đọc chay."""
    if len(candles) < 30:
        return {"error": f"Cần ≥30 nến, hiện có {len(candles)}."}
    stats = pattern_forward_stats(candles, horizons)
    last = len(candles) - 1
    active = []
    for key in detect_at(candles, last):
        fn, side, nbars, vi = PATTERNS[key]
        active.append({
            "pattern": key, "name_vi": vi, "side": side, "bars": nbars,
            "historical": stats.get(key, {}).get("forward", {}),
            "occurrences": stats.get(key, {}).get("count", 0),
        })
    return {
        "candles": len(candles),
        "period": f"{candles[0].get('date','?')} → {candles[-1].get('date','?')}",
        "patterns_catalog": stats,
        "active_on_last_bar": active,
        "how_to_read": (
            "hit_rate = % lần giá đi đúng hướng mô hình sau N phiên trên CHÍNH mã này; "
            "hit_rate ~50% nghĩa là mô hình không có lợi thế ở mã này dù sách nói gì. "
            "n<10: mẫu nhỏ, chỉ tham khảo."
        ),
        "source_note": "Định nghĩa mô hình đối chiếu từ điển 30 mô hình nến (DSC dsc.com.vn), hiệu chỉnh cho đặc thù VN.",
        "mode": "research_only",
    }
