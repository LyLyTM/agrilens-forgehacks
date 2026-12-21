"""Offline command line for field use — no server, no network.

A cooperative staffer with a laptop at a collection point can register
and check lot photos against the same SQLite registry the web app uses:

    python -m agrilens register lot.jpg --crop mango --note "orchard A"
    python -m agrilens check seller-photo.jpg --crop mango
    python -m agrilens list
    python -m agrilens show <lot-id>
    python -m agrilens verify <lot-id>     # integrity seals

`--json` prints the full passport/check JSON for scripting. Exit codes:
0 ok · 1 error / lot not found / broken seal · 2 reuse flagged on
register/check (duplicate or suspicious), so shell scripts can gate on it.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from pathlib import Path

from .pricing import CROPS
from .store import LotStore

BASE = Path(__file__).resolve().parent.parent


def _store(args: argparse.Namespace) -> LotStore:
    db = args.db or os.environ.get("AGRILENS_DB", BASE / "data" / "agrilens.db")
    data = args.data or os.environ.get("AGRILENS_DATA", BASE / "data")
    return LotStore(db, data)


def _summary(result: dict) -> str:
    price = result["price"]
    lines = []
    if result.get("id"):
        lines.append(f"Lot {result['id']} · {result['created_at']}")
    else:
        lines.append("Check only — nothing stored · Chỉ kiểm tra, không lưu")
    lines.append(
        f"{price['label_en']} · {price['label_vi']} — preliminary grade "
        f"{result['grade']} (photo only, not a certification)")
    lines.append(
        f"Reference price: {price['low_vnd_per_kg']:,}–"
        f"{price['high_vnd_per_kg']:,} VND/kg (illustrative demo table, "
        f"±15%; not market data)")
    q = result["quality"]
    lines.append(
        "Indicators: " + ", ".join(
            f"{k}={q[k]}" for k in
            ("sharpness", "freshness", "color_uniformity", "exposure")
            if k in q))
    for reason in q.get("retake_reasons", []):
        lines.append(f"⚠ Retake recommended: {reason}")
    match = result.get("best_match")
    if match is None:
        lines.append("Reuse check: no earlier lots to compare.")
    else:
        lines.append(
            f"Reuse check: {match['verdict']} — closest lot "
            f"{match['lot_id']} (dHash dist {match['dhash_dist']}, "
            f"pHash dist {match['phash_dist']}). {match['explain']}")
    if result.get("passport_hash"):
        lines.append(f"Passport seal: {result['passport_hash'][:16]}…")
    return "\n".join(lines)


def _emit(args: argparse.Namespace, result: dict) -> None:
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_summary(result))


def _flagged(result: dict) -> bool:
    match = result.get("best_match") or {}
    return match.get("verdict") in ("duplicate", "suspicious")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="agrilens", description="AgriLens offline lot passport CLI")
    ap.add_argument("--db", help="SQLite path (default ./data/agrilens.db)")
    ap.add_argument("--data", help="data dir (default ./data)")
    ap.add_argument("--json", action="store_true",
                    help="print full JSON instead of the summary")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, help_text in (
            ("register", "analyze + store a lot photo, print its passport"),
            ("check", "analyze a seller photo, store nothing")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("photo", help="path to the lot photo (JPEG/PNG/…)")
        p.add_argument("--crop", default="generic",
                       choices=sorted(CROPS),
                       help="crop key (default generic)")
        if name == "register":
            p.add_argument("--note", default="",
                           help="free-text note stored on the passport")
    sub.add_parser("list", help="list registered lots, newest first")
    sub.add_parser("demo", help="seed labeled synthetic demo lots "
                   "(incl. one reused photo) to try the app instantly")
    p_exp = sub.add_parser("export", help="export lot registry as CSV "
                           "(cooperative record-keeping)")
    p_exp.add_argument("--out", help="CSV path (default stdout)")
    for name, help_text in (("show", "print one passport"),
                            ("verify", "recompute a passport's seals")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("lot_id")

    args = ap.parse_args(argv)
    store = _store(args)
    try:
        if args.cmd in ("register", "check"):
            data = Path(args.photo).read_bytes()
            if args.cmd == "register":
                result = store.register(data, crop=args.crop,
                                        note=args.note)
            else:
                result = store.check(data, crop=args.crop)
            _emit(args, result)
            return 2 if _flagged(result) else 0
        if args.cmd == "demo":
            from .demo import seed_demo
            lots = seed_demo(store)
            if args.json:
                print(json.dumps(lots, ensure_ascii=False, indent=2))
            else:
                for lot in lots:
                    verdict = (lot.get("best_match") or {}).get(
                        "verdict", "—")
                    print(f"{lot['id']}  {lot['crop']:<12} "
                          f"grade {lot['grade']}  reuse: {verdict}  "
                          f"{lot['note']}")
                print("Demo lots are synthetic and labeled as such. "
                      "Start the web app (python app.py) and open "
                      "/verify/<lot-id> or scan its QR.")
            return 0
        if args.cmd == "export":
            lots = store.list()
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["lot_id", "created_at", "crop", "grade",
                             "price_low_vnd_per_kg", "price_high_vnd_per_kg",
                             "reuse_verdict", "closest_lot",
                             "dhash_dist", "phash_dist",
                             "passport_hash", "note"])
            for lot in lots:
                match = lot.get("best_match") or {}
                writer.writerow([
                    lot["id"], lot["created_at"], lot["crop"], lot["grade"],
                    lot["price"]["low_vnd_per_kg"],
                    lot["price"]["high_vnd_per_kg"],
                    match.get("verdict", ""), match.get("lot_id", ""),
                    match.get("dhash_dist", ""), match.get("phash_dist", ""),
                    lot.get("passport_hash") or "", lot.get("note", "")])
            if args.out:
                Path(args.out).write_text(buf.getvalue(), encoding="utf-8")
                print(f"exported {len(lots)} lots to {args.out}")
            else:
                print(buf.getvalue(), end="")
            return 0
        if args.cmd == "list":
            lots = store.list()
            if args.json:
                print(json.dumps(lots, ensure_ascii=False, indent=2))
            elif not lots:
                print("No lots registered yet.")
            else:
                for lot in lots:
                    verdict = (lot.get("best_match") or {}).get(
                        "verdict", "—")
                    print(f"{lot['id']}  {lot['created_at']}  "
                          f"{lot['crop']:<12} grade {lot['grade']}  "
                          f"reuse: {verdict}")
            return 0
        if args.cmd == "show":
            result = store.get(args.lot_id)
            if result is None:
                print(f"lot {args.lot_id} not found", file=sys.stderr)
                return 1
            _emit(args, result)
            return 0
        if args.cmd == "verify":
            result = store.verify_integrity(args.lot_id)
            if result is None:
                print(f"lot {args.lot_id} not found", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                state = "seals intact ✓" if result["ok"] else \
                    f"SEAL BROKEN ✗ ({result.get('reason', 'see --json')})"
                print(f"Lot {args.lot_id}: {state}")
            return 0 if result["ok"] else 1
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
