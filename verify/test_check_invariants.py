"""check_invariants.py 시험 (이슈 #13). 위반을 일부러 넣어 3종이 각각 잡히는지 본다."""
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_invariants as ci  # noqa: E402

ALLOC = ["PartID", "DemandID", "EventID", "Stage", "SupplyType", "SupplyID", "AllocQty", "SupplyEta", "OnTime"]
RES = ["SupplyType", "SupplyID", "PartID", "TotalQty", "AllocatedQty", "ResidualQty"]
LINE = ["DemandID", "EventID", "PartID", "Qty", "EffectiveNeedDate", "CurrentQty", "OnTimeQty", "MissingEtaQty",
        "FillCurrent", "FillOnTime", "LineStatus", "DataIncomplete"]


def write(folder, name, cols, rows):
    with open(os.path.join(folder, name + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def make(folder, alloc_qty="5", total="8", allocated="5", residual="3", cur="2", ontime="4", qty="6"):
    write(folder, "Allocation", ALLOC, [["P", "D-1", "E", "1", "Stock", "P", alloc_qty, "", "Y"]])
    write(folder, "ResidualSupply", RES, [["Stock", "P", "P", total, allocated, residual]])
    write(folder, "LineStatus", LINE, [["D-1", "E", "P", qty, "2026-12-10", cur, ontime, "0", "", "", "정상", "N"]])


class T(unittest.TestCase):
    def run_case(self, **kw):
        with tempfile.TemporaryDirectory() as folder:
            make(folder, **kw)
            return ci.violations(folder)

    def test_clean(self):
        self.assertEqual(self.run_case(), [])

    def test_inv1_over_allocated(self):
        v = self.run_case(alloc_qty="9", allocated="9", total="8", residual="-1")
        self.assertTrue(any(x.startswith("①") for x in v), v)

    def test_inv2_order(self):
        self.assertTrue(any(x.startswith("②") for x in self.run_case(cur="5", ontime="4")))
        self.assertTrue(any(x.startswith("②") for x in self.run_case(ontime="7", qty="6")))

    def test_inv3_conservation(self):
        self.assertTrue(any(x.startswith("③") for x in self.run_case(residual="2")))

    def test_empty_tables_are_input_error(self):
        for name, cols in (("LineStatus", LINE), ("ResidualSupply", RES)):
            with tempfile.TemporaryDirectory() as folder:
                make(folder)
                write(folder, name, cols, [])
                self.assertEqual(ci.main([folder]), 2, name)

    def test_duplicate_supply_key_is_violation(self):
        with tempfile.TemporaryDirectory() as folder:
            make(folder)
            write(folder, "ResidualSupply", RES, [["Stock", "P", "P", "8", "5", "3"], ["Stock", "P", "P", "5", "5", "0"]])
            self.assertTrue(any("두 번" in x for x in ci.violations(folder)))
            self.assertEqual(ci.main([folder]), 1)

    def test_negative_alloc_is_violation(self):
        v = self.run_case(alloc_qty="-1", allocated="-1", total="8", residual="9")
        self.assertTrue(any("음수" in x for x in v), v)

    def test_bad_columns_and_values_are_input_error_not_violation(self):
        with tempfile.TemporaryDirectory() as folder:
            make(folder)
            write(folder, "LineStatus", [c for c in LINE if c != "OnTimeQty"], [["D-1", "E", "P", "6", "2026-12-10", "2", "0", "", "", "정상", "N"]])
            self.assertEqual(ci.main([folder]), 2)
        with tempfile.TemporaryDirectory() as folder:
            make(folder)
            write(folder, "Allocation", ALLOC, [["P", "D-1", "E", "1", "Stock", "P", "", "", "Y"]])
            self.assertEqual(ci.main([folder]), 2)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(ci.main([folder]), 2)


if __name__ == "__main__":
    unittest.main()
