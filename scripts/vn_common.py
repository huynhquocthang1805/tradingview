# -*- coding: utf-8 -*-
"""Tiện ích chung cho các script của hệ thống giao dịch (stdlib-only).

Mọi script trong scripts/ đều chạy được từ thư mục gốc dự án và tự hạ cấp
khi thiếu mạng/thư viện — không bao giờ làm hỏng hook của Claude Code.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
JOURNAL_DIR = DATA / "journal"
STATE_DIR = DATA / "state"
WATCHLIST = DATA / "watchlist.json"
MCP_SRC = ROOT / "tradingview-mcp" / "src"

TZ_VN = timezone(timedelta(hours=7))


def now_vn() -> datetime:
    return datetime.now(TZ_VN)


def session_phase(now: datetime | None = None) -> dict:
    """Bản sao stdlib của lịch phiên HOSE (đồng bộ với vietnam_service.py)."""
    now = (now or now_vn()).astimezone(TZ_VN)
    hm = now.hour * 60 + now.minute
    if now.weekday() >= 5:
        p, label = "closed", "Cuối tuần — thị trường đóng cửa"
    elif hm < 540:
        p, label = "pre", "Trước giờ (ATO 09:00)"
    elif hm < 555:
        p, label = "ato", "Phiên ATO"
    elif hm < 690:
        p, label = "morning", "Phiên sáng — liên tục"
    elif hm < 780:
        p, label = "lunch", "Nghỉ trưa"
    elif hm < 870:
        p, label = "afternoon", "Phiên chiều — liên tục"
    elif hm < 885:
        p, label = "atc", "Phiên ATC"
    elif hm < 900:
        p, label = "putthrough", "Thỏa thuận sau ATC"
    else:
        p, label = "closed", "Đã đóng cửa"
    return {"phase": p, "label": label, "time": now.strftime("%H:%M %d/%m/%Y")}


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_watchlist() -> dict:
    return load_json(WATCHLIST, {"stocks": [], "indices": ["VNINDEX", "VN30"]})


def journal_path(dt: datetime | None = None) -> Path:
    dt = dt or now_vn()
    return JOURNAL_DIR / f"{dt.strftime('%Y-%m')}.jsonl"


def journal_entries(months_back: int = 3) -> list[dict]:
    out: list[dict] = []
    if not JOURNAL_DIR.exists():
        return out
    files = sorted(JOURNAL_DIR.glob("*.jsonl"))[-max(1, months_back):]
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    return out


def open_predictions(entries: list[dict] | None = None) -> list[dict]:
    entries = entries if entries is not None else journal_entries()
    latest: dict[str, dict] = {}
    for e in entries:
        key = e.get("id") or f"{e.get('symbol')}|{e.get('ts')}"
        latest[key] = {**latest.get(key, {}), **e}
    return [e for e in latest.values() if e.get("status", "open") == "open"]


def try_import_mcp():
    """Thử import gói tradingview_mcp (đã patch VN). Trả về module hoặc None."""
    if str(MCP_SRC) not in sys.path:
        sys.path.insert(0, str(MCP_SRC))
    try:
        from tradingview_mcp.core.services import vietnam_service  # noqa
        return vietnam_service
    except Exception:
        return None


def fmt_num(x, nd=1):
    if x is None:
        return "—"
    try:
        return f"{float(x):,.{nd}f}"
    except Exception:
        return str(x)
