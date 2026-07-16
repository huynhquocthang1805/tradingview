# -*- coding: utf-8 -*-
"""journal.py — Nhật ký DỰ ĐOÁN (không phải lệnh thật), JSONL theo tháng.

Cách dùng:
  python scripts/journal.py add --symbol HOSE:FPT --direction TANG \
      --entry 118000-120000 --stop 112000 --targets 126000,132000 \
      --confidence 72 --thesis "Breakout nền 8 tuần, khối lượng xác nhận"
  python scripts/journal.py hook            # nhận PostToolUse JSON qua stdin
  python scripts/journal.py close --id <id> --outcome win|loss|scratch --note "..."
  python scripts/journal.py list [--all]
  python scripts/journal.py stats

Mỗi bản ghi: id, ts, symbol, direction, entry, stop, targets, confidence,
thesis, invalidation, status(open/closed), outcome, source.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vn_common import journal_entries, journal_path, now_vn, open_predictions  # noqa: E402


def _append(entry: dict) -> Path:
    p = journal_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return p


def cmd_add(a: argparse.Namespace) -> None:
    entry = {
        "id": uuid.uuid4().hex[:10],
        "ts": now_vn().isoformat(timespec="seconds"),
        "symbol": a.symbol.upper(),
        "direction": a.direction.upper(),
        "entry": a.entry,
        "stop": a.stop,
        "targets": a.targets,
        "confidence": a.confidence,
        "thesis": a.thesis,
        "invalidation": a.invalidation,
        "status": "open",
        "source": "manual",
        "mode": "prediction_only",
    }
    p = _append(entry)
    print(f"✅ Đã ghi dự đoán {entry['id']} ({entry['symbol']}) vào {p.name}")


def cmd_hook(_a: argparse.Namespace) -> None:
    """PostToolUse hook: đọc payload JSON từ stdin, trích kế hoạch vn_trade_plan."""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return
    if "vn_trade_plan" not in (payload.get("tool_name") or ""):
        return
    tin = payload.get("tool_input") or {}
    resp = payload.get("tool_response") or {}
    # FastMCP có thể bọc kết quả trong content list — thử mở từng lớp.
    if isinstance(resp, dict) and "structuredContent" in resp:
        resp = resp.get("structuredContent") or {}
    if isinstance(resp, dict) and "result" in resp and isinstance(resp["result"], dict):
        resp = resp["result"]
    plan = resp.get("trade_plan") if isinstance(resp, dict) else None
    pred = resp.get("prediction") if isinstance(resp, dict) else None
    entry = {
        "id": uuid.uuid4().hex[:10],
        "ts": now_vn().isoformat(timespec="seconds"),
        "symbol": (resp.get("symbol") if isinstance(resp, dict) else None)
                  or f"{(tin.get('exchange') or 'hose').upper()}:{(tin.get('symbol') or '?').upper()}",
        "direction": (pred or {}).get("direction"),
        "confidence": (pred or {}).get("confidence"),
        "entry": (plan or {}).get("entry_zone"),
        "stop": (plan or {}).get("stop_loss"),
        "targets": (plan or {}).get("targets"),
        "risk_reward_t2": (plan or {}).get("risk_reward_t2"),
        "thesis": "; ".join((pred or {}).get("evidence") or [])[:400] or None,
        "status": "open",
        "source": "vn_trade_plan (PostTrade hook)",
        "mode": "prediction_only",
    }
    _append(entry)
    # Hook output (stdout) hiển thị ở transcript mode — giữ ngắn gọn.
    print(f"[PostTrade] Đã ghi dự đoán {entry['symbol']} vào nhật ký ({entry['id']}).")


def cmd_close(a: argparse.Namespace) -> None:
    entry = {
        "id": a.id,
        "ts": now_vn().isoformat(timespec="seconds"),
        "status": "closed",
        "outcome": a.outcome,
        "note": a.note,
    }
    _append(entry)
    print(f"✅ Đã đóng dự đoán {a.id} — kết quả: {a.outcome}")


def cmd_list(a: argparse.Namespace) -> None:
    rows = journal_entries() if a.all else open_predictions()
    if not rows:
        print("(nhật ký trống)")
        return
    for e in rows[-50:]:
        print(f"{e.get('id','?'):>10} | {e.get('ts','')[:16]} | {str(e.get('symbol','')):<12} "
              f"| {str(e.get('direction','')):<8} | tin cậy {e.get('confidence','—')}% "
              f"| {e.get('status','open')}{' → ' + str(e.get('outcome')) if e.get('outcome') else ''}")


def cmd_stats(_a: argparse.Namespace) -> None:
    entries = journal_entries(months_back=12)
    merged: dict[str, dict] = {}
    for e in entries:
        k = e.get("id") or f"{e.get('symbol')}|{e.get('ts')}"
        merged[k] = {**merged.get(k, {}), **e}
    closed = [e for e in merged.values() if e.get("status") == "closed"]
    wins = [e for e in closed if e.get("outcome") == "win"]
    losses = [e for e in closed if e.get("outcome") == "loss"]
    n_open = len([e for e in merged.values() if e.get("status", "open") == "open"])
    wr = (len(wins) / len(closed) * 100) if closed else 0.0
    print("── Thống kê nhật ký dự đoán ──")
    print(f"Tổng bản ghi: {len(merged)} | Đang mở: {n_open} | Đã đóng: {len(closed)}")
    print(f"Thắng: {len(wins)} | Thua: {len(losses)} | Tỷ lệ thắng: {wr:.1f}%")
    if closed:
        by_sym: dict[str, list] = {}
        for e in closed:
            by_sym.setdefault(str(e.get("symbol")), []).append(e.get("outcome"))
        worst = sorted(by_sym.items(), key=lambda kv: kv[1].count("loss"), reverse=True)[:3]
        print("Mã thua nhiều nhất:", ", ".join(f"{s} ({o.count('loss')} thua)" for s, o in worst))


def main() -> None:
    ap = argparse.ArgumentParser(description="Nhật ký dự đoán (prediction-only)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("add"); p.set_defaults(fn=cmd_add)
    p.add_argument("--symbol", required=True)
    p.add_argument("--direction", required=True, choices=["TANG", "GIAM", "DINGANG", "TĂNG", "GIẢM", "ĐI NGANG"])
    p.add_argument("--entry", default=None)
    p.add_argument("--stop", default=None)
    p.add_argument("--targets", default=None)
    p.add_argument("--confidence", type=int, default=None)
    p.add_argument("--thesis", default=None)
    p.add_argument("--invalidation", default=None)

    p = sub.add_parser("hook"); p.set_defaults(fn=cmd_hook)

    p = sub.add_parser("close"); p.set_defaults(fn=cmd_close)
    p.add_argument("--id", required=True)
    p.add_argument("--outcome", required=True, choices=["win", "loss", "scratch"])
    p.add_argument("--note", default=None)

    p = sub.add_parser("list"); p.set_defaults(fn=cmd_list)
    p.add_argument("--all", action="store_true")

    p = sub.add_parser("stats"); p.set_defaults(fn=cmd_stats)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
