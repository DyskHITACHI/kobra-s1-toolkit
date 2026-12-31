"""ACE Pro 4-slot filament spool tracker with +10% reserve checks."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path


def get_db_path() -> Path:
    return Path(os.environ.get("KOBRA_SPOOL_DB", str(Path.home() / ".config" / "kobra-spool" / "spools.json")))


def load_db(db_path: Path | None = None) -> dict:
    p = db_path or get_db_path()
    if not p.is_file():
        return {str(i): {"name": "", "material": "", "color": "", "remaining_g": 0.0, "last_dried": ""} for i in range(4)}
    return json.loads(p.read_text(encoding="utf-8"))


def save_db(data: dict, db_path: Path | None = None) -> None:
    p = db_path or get_db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(prog="kobra-spool", description="ACE Pro 4-slot spool tracker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    ps = sub.add_parser("set")
    ps.add_argument("slot", type=int, choices=[0, 1, 2, 3])
    ps.add_argument("name")
    ps.add_argument("material")
    ps.add_argument("color")
    ps.add_argument("remaining_g", type=float)
    pu = sub.add_parser("use")
    pu.add_argument("slot", type=int, choices=[0, 1, 2, 3])
    pu.add_argument("grams", type=float)
    pd = sub.add_parser("dried")
    pd.add_argument("slot", type=int, choices=[0, 1, 2, 3])
    pc = sub.add_parser("check")
    pc.add_argument("grams_needed", type=float)
    pc.add_argument("--slot", type=int, choices=[0, 1, 2, 3])
    args = ap.parse_args()

    db = load_db()
    if args.cmd == "list":
        print(f"{'SLOT':<5}{'NAME':<24}{'MAT':<8}{'COLOR':<14}{'LEFT':>9}{'DRIED':>12}")
        for i in range(4):
            s = db.get(str(i), {})
            print(f"{i:<5}{s.get('name','-'):<24}{s.get('material','-'):<8}{s.get('color','-'):<14}{s.get('remaining_g',0):>8.0f}g{s.get('last_dried','-'):>12}")
        return 0
    if args.cmd == "set":
        db[str(args.slot)] = {
            "name": args.name,
            "material": args.material,
            "color": args.color,
            "remaining_g": max(0.0, args.remaining_g),
            "last_dried": db.get(str(args.slot), {}).get("last_dried", ""),
        }
        save_db(db)
        print(f"OK slot {args.slot}: {args.name} ({args.remaining_g:.0f} g)")
        return 0
    if args.cmd == "use":
        k = str(args.slot)
        cur = float(db.get(k, {}).get("remaining_g", 0.0))
        db[k]["remaining_g"] = max(0.0, round(cur - args.grams, 1))
        save_db(db)
        print(f"OK slot {args.slot}: {cur:.1f}g -> {db[k]['remaining_g']:.1f}g")
        return 0
    if args.cmd == "dried":
        db[str(args.slot)]["last_dried"] = dt.date.today().isoformat()
        save_db(db)
        print(f"OK slot {args.slot} dried={db[str(args.slot)]['last_dried']}")
        return 0
    if args.cmd == "check":
        need = args.grams_needed * 1.10
        if args.slot is not None:
            rem = float(db.get(str(args.slot), {}).get("remaining_g", 0.0))
            ok = rem >= need
            print(f"{'OK' if ok else 'WARN'} slot {args.slot}: {rem:.0f}g vs {need:.0f}g (+10% margin)")
            return 0 if ok else 2
        fits = [i for i in range(4) if float(db.get(str(i), {}).get("remaining_g", 0.0)) >= need]
        if fits:
            print(f"OK matching slots (+10% margin): {fits}")
            return 0
        print(f"WARN no spool with >= {need:.0f}g")
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
