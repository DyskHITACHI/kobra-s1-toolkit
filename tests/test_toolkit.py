"""Unit tests for kobra-s1-toolkit (thermal chamber, FEA, G-code linter, spool tracker, safe-off guard)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kobra_s1_toolkit import cli, preflight, sim, spool


class KobraToolkitTests(unittest.TestCase):
    def test_safe_off_guard_refuses_active_print_and_hot_nozzle(self):
        ok, msg = cli.evaluate_safe_off({"print_stats": {"state": "printing"}, "extruder": {"temperature": 35.0}})
        self.assertFalse(ok)
        self.assertIn("printing", msg)

        ok, msg = cli.evaluate_safe_off({"print_stats": {"state": "standby"}, "extruder": {"temperature": 62.0}})
        self.assertFalse(ok)
        self.assertIn("hot", msg.lower())

        ok, _ = cli.evaluate_safe_off({"print_stats": {"state": "complete"}, "extruder": {"temperature": 41.5}})
        self.assertTrue(ok)

    def test_chamber_thermal_model_ventilation_reduces_temp(self):
        closed = sim.compute_chamber_curve("PLA", door="closed", top_lid="closed", exhaust_fan=0, minutes=180)
        vented = sim.compute_chamber_curve("PLA", door="cracked", top_lid="riser", exhaust_fan=100, minutes=180)
        self.assertGreater(closed["final_temp_c"], vented["final_temp_c"])
        self.assertGreater(closed["t_eq"], 40.0)

    def test_fea_anisotropy_xy_stronger_than_z(self):
        xy = sim.compute_fea_baseline("PETG", length=80, width=20, height=6, force=25, orientation="xy", walls=4, infill=30)
        zz = sim.compute_fea_baseline("PETG", length=80, width=20, height=6, force=25, orientation="z", walls=4, infill=30)
        self.assertGreater(xy["safety_factor"], zz["safety_factor"])
        self.assertEqual(xy["deflection_mm"], zz["deflection_mm"])

    def test_preflight_catches_zebra_and_high_aux_fan(self):
        with tempfile.TemporaryDirectory() as td:
            gp = Path(td) / "sample.gcode"
            gp.write_text(
                "; filament_type = PLA\n"
                "; infill_combination = 1\n"
                "; slice_closing_radius = 0.049\n"
                "; enable_arc_fitting = 1\n"
                "; wall_loops = 2\n"
                "; support_type = tree_slim\n"
                "; support_top_z_distance = 0.32\n"
                "M140 S55\n"
                "M106 P2 S153\n",
                encoding="utf-8",
            )
            meta = preflight.parse_gcode(gp)
            checks = preflight.evaluate(meta)
            levels = {lvl for lvl, _ in checks}
            self.assertIn("FAIL", levels)
            self.assertIn("WARN", levels)
            self.assertTrue(any("Aux fan" in m for _, m in checks))

    def test_spool_db_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "spools.json"
            db = spool.load_db(db_path)
            db["0"] = {"name": "PLA Matte Black", "material": "PLA", "color": "black", "remaining_g": 820.0, "last_dried": ""}
            spool.save_db(db, db_path)
            loaded = spool.load_db(db_path)
            self.assertEqual(loaded["0"]["remaining_g"], 820.0)


if __name__ == "__main__":
    unittest.main()
