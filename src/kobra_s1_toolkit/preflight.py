"""Pre-flight G-code quality & anti-warping linter for Anycubic Kobra S1 Combo."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KEYS = {
    "filament_type",
    "infill_combination",
    "resolution",
    "slice_closing_radius",
    "enable_arc_fitting",
    "wall_loops",
    "brim_type",
    "brim_width",
    "support_type",
    "support_top_z_distance",
    "support_object_xy_distance",
    "filament_max_volumetric_speed",
    "bed_temperature_initial_layer",
    "bed_temperature",
    "hot_plate_temp",
    "nozzle_temperature_initial_layer",
    "nozzle_temperature",
}


def parse_gcode(path: Path) -> dict:
    meta: dict = {}
    aux_max_pct = 0.0
    bed_temps: list[float] = []
    nozzle_temps: list[float] = []
    est_time = None
    fil_g = None
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s.startswith(";"):
                m = re.match(r"^;\s*([a-zA-Z0-9_]+)\s*=\s*(.+)$", s)
                if m and m.group(1) in KEYS:
                    meta[m.group(1)] = m.group(2).strip()
                if est_time is None:
                    mt = re.search(r"estimated printing time.*=\s*(.+)", s, re.I)
                    if mt:
                        est_time = mt.group(1).strip()
                if fil_g is None:
                    mg = re.search(r"total filament used \[g\]\s*=\s*([0-9.,;\s]+)", s, re.I)
                    if mg:
                        fil_g = mg.group(1).strip()
            else:
                ma = re.match(r"^M106\s+P2\s+S([0-9]+)", s)
                if ma:
                    aux_max_pct = max(aux_max_pct, round(int(ma.group(1)) * 100.0 / 255.0, 1))
                mb = re.match(r"^M1[49]0\s+.*S([0-9.]+)", s)
                if mb and float(mb.group(1)) > 0:
                    bed_temps.append(float(mb.group(1)))
                mn = re.match(r"^M10[49]\s+.*S([0-9.]+)", s)
                if mn and float(mn.group(1)) > 0:
                    nozzle_temps.append(float(mn.group(1)))
    meta["aux_fan_max_pct"] = aux_max_pct
    if bed_temps:
        meta["bed_temp_gcode"] = max(bed_temps)
    if nozzle_temps:
        meta["nozzle_temp_gcode"] = max(nozzle_temps)
    if est_time:
        meta["estimated_time"] = est_time
    if fil_g:
        meta["filament_g"] = fil_g
    return meta


def first_float(val) -> float | None:
    if val is None:
        return None
    m = re.search(r"[-+]?[0-9]*\.?[0-9]+", str(val))
    return float(m.group(0)) if m else None


def evaluate(meta: dict) -> list[tuple[str, str]]:
    checks: list[tuple[str, str]] = []
    fil = str(meta.get("filament_type", "")).upper()
    is_pla = ("PLA" in fil) or (fil == "")

    ic = meta.get("infill_combination")
    if ic is not None and str(ic).strip() not in ("0", "0;0", "false", "False"):
        checks.append(("FAIL", f"infill_combination={ic} (gloss-banding/zebra risk! Set to 0)"))
    elif ic is not None:
        checks.append(("OK", "infill_combination=0"))

    scr = first_float(meta.get("slice_closing_radius"))
    if scr is not None:
        if scr == 0 or scr > 0.02:
            checks.append(("WARN", f"slice_closing_radius={scr} (recommended: 0.01)"))
        else:
            checks.append(("OK", f"slice_closing_radius={scr}"))

    eaf = meta.get("enable_arc_fitting")
    if eaf is not None and str(eaf).strip() in ("1", "true", "True"):
        checks.append(("WARN", f"enable_arc_fitting={eaf} (recommended: 0)"))

    bed = meta.get("bed_temp_gcode") or first_float(meta.get("hot_plate_temp")) or first_float(meta.get("bed_temperature"))
    if is_pla and bed is not None:
        if bed < 58 or bed > 63:
            checks.append(("WARN", f"bed_temp={bed:.0f}C for PLA (recommended: 60C to prevent warping)"))
        else:
            checks.append(("OK", f"bed_temp={bed:.0f}C"))

    aux = meta.get("aux_fan_max_pct", 0.0)
    if is_pla and aux > 25:
        checks.append(("WARN", f"Aux fan max={aux:.0f}% for PLA (right-side Aux draft lifts corners! Use 0-20%)"))
    else:
        checks.append(("OK", f"Aux fan max={aux:.0f}%"))

    stype = str(meta.get("support_type", ""))
    top_z = first_float(meta.get("support_top_z_distance"))
    if "slim" in stype.lower() and top_z is not None and top_z > 0.26:
        checks.append(("WARN", f"support={stype} with Top Z={top_z} (use tree_strong/snug and Z=0.20-0.24 for narrow overhangs)"))

    walls = first_float(meta.get("wall_loops"))
    if walls is not None and walls < 3:
        checks.append(("WARN", f"wall_loops={int(walls)} (consider 3 walls to hide infill show-through on translucent PLA)"))

    return checks or [("OK", "No violations detected")]


def main() -> int:
    ap = argparse.ArgumentParser(description="Pre-flight G-code linter for Anycubic Kobra S1 Combo")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    p = Path(args.file)
    if not p.is_file():
        print(f"ERROR: file not found: {p}", file=sys.stderr)
        return 1
    meta = parse_gcode(p)
    checks = evaluate(meta)
    has_fail = any(lvl == "FAIL" for lvl, _ in checks)
    if args.json:
        print(json.dumps({"file": str(p), "meta": meta, "checks": [{"level": l, "msg": m} for l, m in checks]}, indent=2))
    else:
        print(f"PREFLIGHT: {p.name}")
        for k in ("filament_type", "estimated_time", "filament_g", "nozzle_temp_gcode", "bed_temp_gcode", "aux_fan_max_pct", "wall_loops", "brim_type", "brim_width", "filament_max_volumetric_speed", "resolution"):
            if k in meta:
                print(f"  {k}: {meta[k]}")
        for lvl, msg in checks:
            print(f"  [{lvl}] {msg}")
    return 2 if has_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
