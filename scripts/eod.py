# -*- coding: utf-8 -*-
"""eod.py — Lưu trạng thái cuối ngày/cuối phiên làm việc (EndOfDay hook).

Ghi data/state/latest.json (+ bản theo ngày) gồm: chỉ số, breadth,
watchlist, số dự đoán mở, trạng thái rủi ro — để PreMarket hôm sau nạp lại
và statusline hiển thị. Offline-safe: thiếu mạng thì vẫn lưu phần cục bộ.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import (  # noqa: E402
    STATE_DIR, load_watchlist, now_vn, open_predictions, save_json,
    session_phase, try_import_mcp,
)


def main() -> None:
    state = {
        "date": now_vn().strftime("%Y-%m-%d"),
        "saved_at": now_vn().isoformat(timespec="seconds"),
        "session_at_save": session_phase(),
        "watchlist": load_watchlist(),
        "open_predictions": len(open_predictions()),
        "risk_status": "OK",
        "indices": {},
        "breadth": {},
        "mode": "prediction_only",
    }

    vs = try_import_mcp()
    if vs is not None:
        try:
            ov = vs.vn_market_overview("1D", limit=5)
            if not ov.get("error"):
                state["indices"] = ov.get("indices", {})
                state["breadth"] = ov.get("breadth", {})
                state["top_gainers"] = ov.get("top_gainers", [])
                state["top_losers"] = ov.get("top_losers", [])
        except Exception:
            pass

    save_json(STATE_DIR / "latest.json", state)
    save_json(STATE_DIR / f"{state['date']}.json", state)
    print(f"[EndOfDay] Đã lưu trạng thái {state['date']} "
          f"({'kèm dữ liệu chỉ số' if state['indices'] else 'chỉ phần cục bộ — offline'}).")


if __name__ == "__main__":
    main()
