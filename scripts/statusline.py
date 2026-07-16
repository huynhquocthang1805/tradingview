# -*- coding: utf-8 -*-
"""statusline.py — Bảng điều khiển giao dịch trực tiếp (1 dòng, stdlib-only).

Claude Code gọi script này liên tục và truyền JSON phiên qua stdin.
Hiển thị: phiên thị trường · VNINDEX (cache EOD) · số dự đoán mở · model.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import STATE_DIR, load_json, open_predictions, session_phase, fmt_num  # noqa: E402

PHASE_ICON = {
    "pre": "🌅", "ato": "🔔", "morning": "📈", "lunch": "🍜",
    "afternoon": "📈", "atc": "🔔", "putthrough": "🤝", "closed": "🌙",
}


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        payload = {}
    model = (payload.get("model") or {}).get("display_name") or "Claude"

    ph = session_phase()
    icon = PHASE_ICON.get(ph["phase"], "📊")

    state = load_json(STATE_DIR / "latest.json", {})
    idx = state.get("indices", {}).get("HOSE:VNINDEX") or {}
    vni = ""
    if idx.get("close"):
        chg = idx.get("change_pct")
        arrow = "▲" if (chg or 0) >= 0 else "▼"
        vni = f" | VNINDEX {fmt_num(idx['close'])} {arrow}{fmt_num(abs(chg or 0), 2)}%*"

    try:
        n_open = len(open_predictions())
    except Exception:
        n_open = 0

    risk = state.get("risk_status", "OK")
    print(f"{icon} {ph['label']} ({ph['time'][:5]}){vni} | Dự đoán mở: {n_open} | Rủi ro: {risk} | {model}")


if __name__ == "__main__":
    main()
