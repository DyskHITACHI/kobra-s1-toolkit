"""Thermal chamber (lumped-capacitance) + anisotropic XY/Z FEA simulator for enclosed CoreXY FDM printers."""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import tempfile

MATERIALS = {
    "PLA":  {"E_mpa": 3200, "nu": 0.36, "sy_xy": 48.0, "sy_z": 26.0, "tg": 57.0, "chamber_warn": 38.0, "chamber_max": 42.0, "bed_default": 60, "nozzle_default": 210, "part_fan": "80-100%", "aux_fan": "0-20% (anti-warp)", "exhaust_fan": "60-100%", "door_rec": "cracked door or vented top lid / riser"},
    "PETG": {"E_mpa": 2100, "nu": 0.38, "sy_xy": 42.0, "sy_z": 25.0, "tg": 78.0, "chamber_warn": 48.0, "chamber_max": 55.0, "bed_default": 80, "nozzle_default": 245, "part_fan": "30-50%", "aux_fan": "0-20%", "exhaust_fan": "20-40%", "door_rec": "closed or slightly cracked"},
    "ABS":  {"E_mpa": 2000, "nu": 0.35, "sy_xy": 38.0, "sy_z": 22.0, "tg": 100.0, "chamber_warn": 65.0, "chamber_max": 75.0, "bed_default": 100, "nozzle_default": 260, "part_fan": "0-20%", "aux_fan": "0%", "exhaust_fan": "0-15% (filtered)", "door_rec": "closed (preheat 15-20 min)"},
    "ASA":  {"E_mpa": 2050, "nu": 0.35, "sy_xy": 40.0, "sy_z": 23.0, "tg": 98.0, "chamber_warn": 65.0, "chamber_max": 75.0, "bed_default": 100, "nozzle_default": 260, "part_fan": "0-25%", "aux_fan": "0%", "exhaust_fan": "0-15% (filtered)", "door_rec": "closed (preheat 15-20 min)"},
    "TPU":  {"E_mpa": 50,   "nu": 0.48, "sy_xy": 22.0, "sy_z": 16.0, "tg": 55.0, "chamber_warn": 36.0, "chamber_max": 42.0, "bed_default": 45, "nozzle_default": 225, "part_fan": "60-100%", "aux_fan": "0-30%", "exhaust_fan": "50-100%", "door_rec": "open/cracked to prevent extruder softening"},
}


def compute_chamber_curve(
    material: str,
    ambient: float = 22.0,
    bed_temp: float | None = None,
    nozzle_temp: float | None = None,
    minutes: int = 180,
    door: str = "closed",
    top_lid: str = "closed",
    aux_fan: int = 20,
    exhaust_fan: int = 50,
) -> dict:
    mat = MATERIALS[material.upper()]
    t_bed = bed_temp if bed_temp is not None else mat["bed_default"]
    t_noz = nozzle_temp if nozzle_temp is not None else mat["nozzle_default"]
    door_loss = {"closed": 0.0, "cracked": 0.38, "open": 0.72}[door]
    lid_loss = {"closed": 0.0, "riser": 0.16, "open": 0.48}[top_lid]
    exhaust_loss = 0.45 * (exhaust_fan / 100.0)
    aux_mix = 0.06 * (aux_fan / 100.0)
    total_loss_factor = 1.0 + door_loss + lid_loss + exhaust_loss + aux_mix
    t_eq = ambient + (t_bed - ambient) * (0.56 / total_loss_factor) + (t_noz - 200.0) * 0.025 + 2.0
    tau_min = max(12.0, 42.0 / total_loss_factor)

    checkpoints = sorted({t for t in [0, 15, 30, 45, 60, 90, 120, 180, 240, minutes] if t <= minutes})
    points = []
    for m in checkpoints:
        tc = ambient + (t_eq - ambient) * (1.0 - math.exp(-m / tau_min))
        status = "ALERT" if tc >= mat["chamber_max"] else ("WARN" if tc >= mat["chamber_warn"] else "OK")
        points.append({"minute": m, "temp_c": round(tc, 1), "status": status})

    return {
        "material": material.upper(),
        "t_eq": round(t_eq, 1),
        "tau_min": round(tau_min, 1),
        "bed_temp": t_bed,
        "nozzle_temp": t_noz,
        "points": points,
        "final_temp_c": points[-1]["temp_c"],
    }


def compute_fea_baseline(
    material: str,
    length: float,
    width: float,
    height: float,
    force: float,
    orientation: str = "xy",
    walls: int = 4,
    infill: int = 25,
) -> dict:
    mat = MATERIALS[material.upper()]
    moment_of_inertia = width * (height ** 3) / 12.0
    sigma_max = (force * length) * (height / 2.0) / moment_of_inertia
    delta_max = force * (length ** 3) / (3.0 * mat["E_mpa"] * moment_of_inertia)
    infill_factor = 0.35 + 0.65 * (infill / 100.0)
    wall_bonus = min(1.0, 0.5 + 0.08 * walls)
    eff_factor = min(1.0, infill_factor * wall_bonus)
    sy_use = (mat["sy_xy"] if orientation == "xy" else mat["sy_z"]) * eff_factor
    safety_factor = sy_use / max(sigma_max, 1e-6)
    return {
        "effective_yield_mpa": round(sy_use, 2),
        "bending_stress_mpa": round(sigma_max, 2),
        "deflection_mm": round(delta_max, 3),
        "safety_factor": round(safety_factor, 2),
        "effective_modulus_mpa": round(mat["E_mpa"] * eff_factor, 1),
        "nu": mat["nu"],
    }


def sim_chamber(args: argparse.Namespace) -> None:
    mat = MATERIALS[args.material.upper()]
    res = compute_chamber_curve(
        material=args.material,
        ambient=args.ambient,
        bed_temp=args.bed_temp,
        nozzle_temp=args.nozzle_temp,
        minutes=args.minutes,
        door=args.door,
        top_lid=args.top_lid,
        aux_fan=args.aux_fan,
        exhaust_fan=args.exhaust_fan,
    )
    print(f"=== Kobra S1 Thermal Chamber Simulation ({res['material']}) ===")
    print(f"Ambient: {args.ambient:.1f} C | Bed: {res['bed_temp']:.0f} C | Nozzle: {res['nozzle_temp']:.0f} C")
    print(f"Enclosure: door={args.door}, top_lid={args.top_lid}, aux_fan={args.aux_fan}%, exhaust_fan={args.exhaust_fan}%")
    print(f"Estimated equilibrium (T_eq): {res['t_eq']:.1f} C | Time constant (tau): {res['tau_min']:.0f} min\n")
    print("  Time [min] | Est. Chamber [C] | Status")
    print("  -----------+------------------+---------------------------------------")
    for pt in res["points"]:
        label = {
            "OK": "OK",
            "WARN": "WARN: elevated chamber temp",
            "ALERT": "ALERT: heat-creep / clog risk!",
        }[pt["status"]]
        print(f"  {pt['minute']:10d} | {pt['temp_c']:16.1f} | {label}")
    print("\n=== Recommendations ===")
    print(f"  - Part cooling fan: {mat['part_fan']}")
    print(f"  - Aux fan:          {mat['aux_fan']}")
    print(f"  - Exhaust fan:      {mat['exhaust_fan']}")
    print(f"  - Enclosure:        {mat['door_rec']}")


def sim_fea_beam(args: argparse.Namespace) -> None:
    L, W, H, F = args.length, args.width, args.height, args.force
    res = compute_fea_baseline(args.material, L, W, H, F, args.orientation, args.walls, args.infill)
    mat = MATERIALS[args.material.upper()]
    print(f"=== FEA Strength Check: {args.material.upper()} ({L}x{W}x{H} mm, F={F} N, {args.orientation.upper()}) ===")
    print(f"Walls: {args.walls} | Infill: {args.infill}% | Layer orientation: {args.orientation.upper()}")
    print(f"Effective yield strength: {res['effective_yield_mpa']:.1f} MPa (XY={mat['sy_xy']} / Z={mat['sy_z']} MPa)")
    print(f"Analytical bending stress: {res['bending_stress_mpa']:.2f} MPa | Deflection: {res['deflection_mm']:.3f} mm | SF: {res['safety_factor']:.2f}x")

    ccx, gmsh = shutil.which("ccx"), shutil.which("gmsh")
    if ccx and gmsh:
        tmp = tempfile.mkdtemp(prefix="ks1fea_")
        try:
            geo = os.path.join(tmp, "beam.geo")
            lc = max(min(W, H) / 3.0, 1.5)
            with open(geo, "w", encoding="utf-8") as f:
                f.write(
                    f'SetFactory("OpenCASCADE");\nBox(1) = {{0, 0, 0, {L}, {W}, {H}}};\n'
                    f"Mesh.CharacteristicLengthMin = {lc};\nMesh.CharacteristicLengthMax = {lc * 1.4};\n"
                    'Physical Volume("SOLID") = {1};\nMesh.ElementOrder = 2;\n'
                )
            subprocess.run([gmsh, "-3", geo, "-format", "inp", "-o", os.path.join(tmp, "mesh.inp")], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            nodes, in_node = {}, False
            with open(os.path.join(tmp, "mesh.inp"), encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if s.upper().startswith("*NODE"):
                        in_node = True
                        continue
                    if s.startswith("*"):
                        in_node = False
                        continue
                    if in_node and s:
                        parts = [p.strip() for p in s.split(",")]
                        nodes[int(parts[0])] = (float(parts[1]), float(parts[2]), float(parts[3]))
            fix_nids = [nid for nid, (x, _, _) in nodes.items() if abs(x) < 1e-3]
            tip_nids = [nid for nid, (x, _, _) in nodes.items() if abs(x - L) < 1e-3]
            fy_per_node = -F / max(1, len(tip_nids))
            job = os.path.join(tmp, "job")
            with open(job + ".inp", "w", encoding="utf-8") as f:
                f.write("*INCLUDE, INPUT=mesh.inp\n*NSET, NSET=FIX\n")
                for i in range(0, len(fix_nids), 10):
                    f.write(",".join(map(str, fix_nids[i:i + 10])) + "\n")
                f.write("*NSET, NSET=LOAD\n")
                for i in range(0, len(tip_nids), 10):
                    f.write(",".join(map(str, tip_nids[i:i + 10])) + "\n")
                f.write(f"*MATERIAL, NAME=FDM\n*ELASTIC\n{res['effective_modulus_mpa']}, {res['nu']}\n")
                f.write("*SOLID SECTION, ELSET=SOLID, MATERIAL=FDM\n*BOUNDARY\nFIX, 1, 3, 0.0\n")
                f.write(f"*STEP\n*STATIC\n*CLOAD\nLOAD, 3, {fy_per_node:.6f}\n*NODE FILE\nU\n*EL FILE\nS\n*NODE PRINT, NSET=LOAD\nU\n*END STEP\n")
            subprocess.run([ccx, "-i", "job"], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            dat_path = job + ".dat"
            if os.path.exists(dat_path):
                max_u = 0.0
                with open(dat_path, encoding="utf-8") as f:
                    for line in f:
                        parts = line.split()
                        if len(parts) == 4:
                            try:
                                max_u = max(max_u, abs(float(parts[3])))
                            except ValueError:
                                pass
                print(f"CalculiX 3D FEA ({len(nodes)} nodes): max deflection = {max_u:.3f} mm")
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"(CalculiX 3D step skipped: {exc})")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    sf = res["safety_factor"]
    if sf < 1.5:
        print("VERDICT: TOO WEAK — increase walls (4-6), infill (35-60% gyroid), thickness, or reorient load into XY.")
    elif sf < 2.5:
        print("VERDICT: ADEQUATE with modest margin (4 walls, 25-35% gyroid recommended).")
    else:
        print("VERDICT: STRONG (high safety margin).")


def main() -> int:
    p = argparse.ArgumentParser(description="KS1 Thermal Chamber + Anisotropic FEA Simulator")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("chamber", help="Simulate enclosed chamber temperature & fan recommendations")
    pc.add_argument("--material", default="PLA", choices=list(MATERIALS) + [k.lower() for k in MATERIALS])
    pc.add_argument("--bed-temp", type=float, default=None)
    pc.add_argument("--nozzle-temp", type=float, default=None)
    pc.add_argument("--ambient", type=float, default=22.0)
    pc.add_argument("--minutes", type=int, default=180)
    pc.add_argument("--door", default="closed", choices=["closed", "cracked", "open"])
    pc.add_argument("--top-lid", default="closed", choices=["closed", "riser", "open"])
    pc.add_argument("--aux-fan", type=int, default=20)
    pc.add_argument("--exhaust-fan", type=int, default=50)

    pf = sub.add_parser("fea", help="Run analytical + optional CalculiX 3D FEA cantilever check")
    pf.add_argument("--material", default="PETG", choices=list(MATERIALS) + [k.lower() for k in MATERIALS])
    pf.add_argument("--length", type=float, required=True)
    pf.add_argument("--width", type=float, required=True)
    pf.add_argument("--height", type=float, required=True)
    pf.add_argument("--force", type=float, required=True, help="Tip load in Newtons (1 kg ~ 9.81 N)")
    pf.add_argument("--orientation", default="xy", choices=["xy", "z"])
    pf.add_argument("--walls", type=int, default=4)
    pf.add_argument("--infill", type=int, default=25)

    args = p.parse_args()
    if args.cmd == "chamber":
        sim_chamber(args)
    else:
        sim_fea_beam(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
