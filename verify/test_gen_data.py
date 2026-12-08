"""gen_data.py 단위 시험. 실행: python -I verify/test_gen_data.py

기대값은 계약서 9.1·9.2를 시험 안에 다시 적은 것이다(생성기 상수와 독립 대조).
CC-2·CC-3 CountDate=2026-12-06은 계약서에 없는 가정값이다.
"""
import csv
import hashlib
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_data as g  # noqa: E402

STATES = ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7a", "S7b", "S8"]
TABLE_NAMES = ["Settings", "Events", "Demand", "Inventory", "Inbound", "Returns",
               "CycleCount", "ResponseOptions", "ColumnMap", "ValueMap"]
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read_dir(d):
    out = {}
    for t in TABLE_NAMES:
        with open(os.path.join(d, t + ".csv"), encoding="utf-8", newline="") as f:
            out[t] = list(csv.reader(f))
    return out


def rows(tables, name):
    return [list(r.get(c, "") for c in g.COLUMNS[name]) for r in tables[name]]


def tree_hash(root):
    h = hashlib.sha256()
    for dp, _, fs in sorted(os.walk(root)):
        for fn in sorted(fs):
            p = os.path.join(dp, fn)
            h.update(os.path.relpath(p, root).encode())
            with open(p, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def opt(state, oid):
    return next(r for r in g.build_golden(state)["ResponseOptions"] if r["OptionID"] == oid)


def setting(state, key):
    return next(r["Value"] for r in g.build_golden(state)["Settings"] if r["Key"] == key)


class GoldenS0(unittest.TestCase):
    def setUp(self):
        self.s0 = g.build_golden("S0")

    def test_column_names_match_contract(self):
        self.assertEqual(g.COLUMNS["Events"], ["EventID", "EventName", "InstallDate", "Status", "Priority"])
        self.assertEqual(len(g.COLUMNS["Inbound"]), 14)
        self.assertEqual(len(g.COLUMNS["ResponseOptions"]), 20)
        self.assertEqual(g.COLUMNS["ValueMap"], ["TableName", "Column", "SourceValue", "StandardValue"])

    def test_row_counts(self):
        counts = {t: len(self.s0[t]) for t in TABLE_NAMES}
        self.assertEqual(counts, {"Settings": 9, "Events": 4, "Demand": 4, "Inventory": 4, "Inbound": 1,
                                  "Returns": 1, "CycleCount": 3, "ResponseOptions": 3,
                                  "ColumnMap": 0, "ValueMap": 0})

    def test_settings_defaults(self):
        self.assertEqual({r["Key"]: r["Value"] for r in self.s0["Settings"]}, {
            "AsOfDate": "2026-12-07", "PrimaryCenter": "CEN-P", "PriorityOrder": "Asc",
            "BufferDays": "0", "DelayCostPerDay": "20", "CostUnit": "만원", "ToleranceQty": "0",
            "InboundPolicy": "Sequential", "DefaultSnapshotDate": "1900-01-01"})

    def test_events_demand(self):
        self.assertEqual([(r[0], r[2], r[3], r[4]) for r in rows(self.s0, "Events")], [
            ("EV-A", "2026-12-10", "Confirmed", "1"), ("EV-B", "2026-12-12", "Confirmed", "1"),
            ("EV-C", "2026-12-14", "Confirmed", "2"), ("EV-D", "2026-12-15", "Planned", "3")])
        self.assertEqual(rows(self.s0, "Demand"), [
            ["D-01", "EV-A", "PART-001", "10", "2026-12-09", "Y"],
            ["D-02", "EV-B", "PART-001", "10", "2026-12-11", "Y"],
            ["D-03", "EV-C", "PART-002", "6", "2026-12-13", "Y"],
            ["D-04", "EV-D", "PART-003", "5", "2026-12-14", "Y"]])

    def test_inventory(self):
        inv = rows(self.s0, "Inventory")
        self.assertEqual(inv, [["PART-001", "CEN-P", "15", "0", "2026-12-07"],
                               ["PART-001", "CEN-S", "7", "2", "2026-12-07"],
                               ["PART-002", "CEN-P", "4", "0", "2026-12-07"],
                               ["PART-003", "CEN-P", "20", "0", "2026-12-07"]])
        self.assertEqual(sum(int(r[2]) for r in inv), 46)

    def test_inbound_returns_cyclecount(self):
        self.assertEqual(rows(self.s0, "Inbound"), [["IB-001", "PART-001", "CEN-P", "5", "", "2026-12-14",
                                                     "확정", "Open", "", "", "", "", "", ""]])
        self.assertEqual(rows(self.s0, "Returns"),
                         [["RET-001", "PART-002", "CEN-P", "2", "2026-12-10", "Pending", ""]])
        self.assertEqual(rows(self.s0, "CycleCount"), [
            ["CC-1", "PART-001", "CEN-P", "2026-12-06", "15", "15"],
            ["CC-2", "PART-002", "CEN-P", "2026-12-06", "4", "3"],
            ["CC-3", "PART-003", "CEN-P", "2026-12-06", "20", "20"]])

    def test_response_options(self):
        self.assertEqual(rows(self.s0, "ResponseOptions"), [
            ["OPT-T", "EV-B", "PART-001", "Transfer", "CEN-S", "5", "2026-12-10", "확정", "2026-12-09",
             "Ground", "", "1", "0", "35", "", "", "", "", "", "Proposed"],
            ["OPT-E", "EV-B", "PART-001", "Expedite", "", "5", "2026-12-11", "확정", "2026-12-08",
             "Air", "DAP", "2", "1", "120", "", "", "", "", "", "Proposed"],
            ["OPT-R", "EV-B", "PART-001", "Reschedule", "", "0", "", "", "", "", "", "", "", "80",
             "2026-12-14", "2026-12-15", "", "", "", "Proposed"]])


class Patches(unittest.TestCase):
    def changed_cells(self, state):
        """S0 대비 달라진 칸 집합: {(표, 키, 열)}"""
        base, new = g.build_golden("S0"), g.build_golden(state)
        keycol = {"Settings": "Key"}
        diff = set()
        for t in TABLE_NAMES:
            self.assertEqual(len(base[t]), len(new[t]))
            kc = keycol.get(t, g.COLUMNS[t][0])
            for a, b in zip(base[t], new[t]):
                for c in g.COLUMNS[t]:
                    if a.get(c, "") != b.get(c, ""):
                        diff.add((t, a[kc], c))
        return diff

    def test_ten_states_defined(self):
        self.assertEqual(list(g.STATE_PATCHES), STATES)

    def test_changed_cells_exactly(self):
        O = "ResponseOptions"
        expected = {
            "S0": set(),
            "S1": {(O, "OPT-T", "Status")},
            "S2": {(O, "OPT-T", "Status"), (O, "OPT-T", "ETA")},
            "S3": {("Settings", "AsOfDate", "Value"), (O, "OPT-T", "Status"), (O, "OPT-T", "ETA"),
                   (O, "OPT-T", "ReceivedDate")},
            "S4": {(O, "OPT-R", "Status")},
            "S5": {(O, "OPT-E", "Status")},
            "S6": {(O, "OPT-T", "Status"), (O, "OPT-T", "ETA"), (O, "OPT-T", "ShipDate")},
            "S7a": set(),
            "S7b": {("Settings", "AsOfDate", "Value"), ("Returns", "RET-001", "InspectionStatus"),
                    ("Returns", "RET-001", "PassedDate")},
            "S8": {(O, "OPT-T", "Status"), (O, "OPT-T", "Qty")},
        }
        for s in STATES:
            with self.subTest(state=s):
                self.assertEqual(self.changed_cells(s), expected[s])

    def test_patch_values(self):
        self.assertEqual(opt("S1", "OPT-T")["Status"], "Selected")
        self.assertEqual({o["Status"] for o in g.build_golden("S1")["ResponseOptions"]
                          if o["OptionID"] != "OPT-T"}, {"Proposed"})
        self.assertEqual(opt("S2", "OPT-T")["ETA"], "2026-12-12")
        self.assertEqual(setting("S3", "AsOfDate"), "2026-12-12")
        t = opt("S3", "OPT-T")
        self.assertEqual((t["Status"], t["ETA"], t["ReceivedDate"]), ("Received", "2026-12-12", "2026-12-12"))
        self.assertEqual(opt("S4", "OPT-R")["Status"], "Selected")
        self.assertEqual(opt("S5", "OPT-E")["Status"], "Selected")
        t = opt("S6", "OPT-T")
        self.assertEqual((t["ETA"], t["ShipDate"], t["TransitDays"], t["CustomsDays"]), ("", "", "1", "0"))
        self.assertEqual(setting("S7b", "AsOfDate"), "2026-12-08")
        r = g.build_golden("S7b")["Returns"][0]
        self.assertEqual((r["InspectionStatus"], r["PassedDate"]), ("Passed", "2026-12-08"))
        self.assertEqual(opt("S8", "OPT-T")["Qty"], "6")

    def test_build_does_not_mutate_shared_base(self):
        g.build_golden("S3")
        self.assertEqual(opt("S0", "OPT-T")["Status"], "Proposed")

    def test_bad_patch_target_raises(self):
        with self.assertRaises(KeyError):
            g.apply_patch(g.build_golden("S0"), [("Events", "EV-ZZ", "Status", "Done")])


class Files(unittest.TestCase):
    def test_golden_files_and_format(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(g.main(["golden", "--out", d]), 0)
            self.assertEqual(sorted(os.listdir(d)), sorted(STATES))
            n = 0
            for s in STATES:
                self.assertEqual(sorted(os.listdir(os.path.join(d, s))),
                                 sorted(t + ".csv" for t in TABLE_NAMES))
                n += len(os.listdir(os.path.join(d, s)))
            self.assertEqual(n, 100)
            with open(os.path.join(d, "S0", "Events.csv"), "rb") as f:
                raw = f.read()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.startswith(b"EventID,EventName,InstallDate,Status,Priority\n"))
            t = read_dir(os.path.join(d, "S0"))
            self.assertEqual(len(t["Events"]), 5)
            self.assertEqual(t["ColumnMap"], [g.COLUMNS["ColumnMap"]])
            self.assertEqual(t["ValueMap"], [g.COLUMNS["ValueMap"]])
            # S7a는 S0와 같은 입력
            self.assertEqual(tree_hash(os.path.join(d, "S0")), tree_hash(os.path.join(d, "S7a")))

    def test_all_command_layout_and_determinism(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            g.main(["all", "--out", a])
            g.main(["all", "--out", b])
            self.assertEqual(sorted(os.listdir(a)), ["alt", "golden", "random"])
            self.assertEqual(sorted(os.listdir(os.path.join(a, "random"))),
                             sorted("seed%d" % i for i in range(1, 11)))
            self.assertEqual(tree_hash(a), tree_hash(b))


def all_tables_for_checks():
    yield "S0", g.build_golden("S0")
    for s in range(1, 11):
        yield "seed%d" % s, g.build_random(s)


class Validity(unittest.TestCase):
    def test_allowed_values_dates_ints_pk(self):
        for name, t in all_tables_for_checks():
            with self.subTest(name=name):
                g.check(t)  # 자체 점검 함수가 통과해야 한다
                for tn in TABLE_NAMES:
                    for r in t[tn]:
                        for c in g.COLUMNS[tn]:
                            if c.endswith("Date") or c == "ETA":
                                if r.get(c, ""):
                                    self.assertRegex(r[c], DATE)
                self.assertTrue(all(r["Status"] in g.ALLOWED["Events.Status"] for r in t["Events"]))
                self.assertTrue(all(r["IsRequired"] in "YN" for r in t["Demand"]))

    def test_check_rejects_bad_value(self):
        t = g.build_golden("S0")
        t["Events"][0]["Status"] = "Bogus"
        with self.assertRaises(AssertionError):
            g.check(t)


class Alt(unittest.TestCase):
    def test_all_standard_columns_mapped_and_renamed(self):
        alt = g.build_alt()
        cm = {(r["TableName"], r["StandardColumn"]): r["SourceColumn"] for r in alt["ColumnMap"]}
        for tn in TABLE_NAMES[:8]:
            for c in g.COLUMNS[tn]:
                self.assertIn((tn, c), cm)
                self.assertNotEqual(cm[(tn, c)], c)  # 모든 표준 열을 최소 1개 이상 바꾼다
        self.assertTrue(alt["ValueMap"])

    def test_restore_equals_s0(self):
        alt = g.build_alt()
        cm = {(r["TableName"], r["SourceColumn"]): r["StandardColumn"] for r in alt["ColumnMap"]}
        vm = {(r["TableName"], r["Column"], r["SourceValue"]): r["StandardValue"] for r in alt["ValueMap"]}
        s0 = g.build_golden("S0")
        for tn in TABLE_NAMES[:8]:
            self.assertEqual(len(alt[tn]), len(s0[tn]))
            for ar, sr in zip(alt[tn], s0[tn]):
                restored = {}
                for src, v in ar.items():
                    std = cm[(tn, src)]
                    restored[std] = vm.get((tn, std, v), v)
                self.assertEqual({k: restored.get(k, "") for k in g.COLUMNS[tn]},
                                 {k: sr.get(k, "") for k in g.COLUMNS[tn]})

    def test_status_codes_differ(self):
        alt = g.build_alt()
        vm = {(r["TableName"], r["Column"], r["SourceValue"]): r["StandardValue"] for r in alt["ValueMap"]}
        self.assertEqual(vm[("Events", "Status", "CNF")], "Confirmed")
        self.assertEqual(vm[("Demand", "IsRequired", "1")], "Y")
        self.assertEqual(vm[("Demand", "IsRequired", "0")], "N")
        self.assertEqual({r["SRC_STATUS"] for r in alt["Events"]}, {"CNF", "PLN"})


class Random(unittest.TestCase):
    def test_same_seed_same_result_other_seed_differs(self):
        self.assertEqual(g.build_random(3), g.build_random(3))
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            g.main(["random", "--seed", "1", "--out", a])
            g.main(["random", "--seed", "2", "--out", b])
            self.assertNotEqual(tree_hash(a), tree_hash(b))

    def test_does_not_touch_global_random(self):
        import random
        random.seed(5)
        x = random.random()
        random.seed(5)
        g.build_random(4)
        self.assertEqual(random.random(), x)

    def test_shape(self):
        for s in range(1, 11):
            t = g.build_random(s)
            self.assertEqual(len(t["Events"]), 4)
            self.assertEqual({r["PartID"] for r in t["Inventory"]},
                             {"PART-%03d" % i for i in range(1, 11)})
            self.assertEqual({r["CenterID"] for r in t["Inventory"]}, {"CEN-P", "CEN-S", "CEN-T"})

    def test_boundaries_each_seed(self):
        for s in range(1, 11):
            with self.subTest(seed=s):
                t = g.build_random(s)
                prio = {e["EventID"]: e["Priority"] for e in t["Events"]}
                keys = [(d["NeedDate"], prio[d["EventID"]]) for d in t["Demand"]]
                self.assertTrue(len(keys) != len(set(keys)), "동률 없음")
                self.assertTrue(any(r["ETA"] == "" for r in t["Inbound"]), "ETA 공란 없음")
                # 부족분 = 수요 - 주창고 OnHand (예약 0 가정으로 만든 열)
                onhand = {r["PartID"]: int(r["OnHandQty"]) - int(r["ReserveQty"])
                          for r in t["Inventory"] if r["CenterID"] == "CEN-P"}
                short = {(d["EventID"], d["PartID"]): int(d["Qty"]) - onhand[d["PartID"]]
                         for d in t["Demand"] if int(d["Qty"]) > onhand[d["PartID"]]}
                opts = [(o, short[(o["EventID"], o["PartID"])]) for o in t["ResponseOptions"]
                        if (o["EventID"], o["PartID"]) in short and o["OptionType"] != "Reschedule"]
                self.assertTrue(any(int(o["Qty"]) < sh for o, sh in opts), "부분 수량 없음")
                self.assertTrue(any(int(o["Qty"]) > sh for o, sh in opts), "초과 충족 없음")
                need = {(d["PartID"], d["NeedDate"]) for d in t["Demand"]}
                self.assertTrue(any((i["PartID"], i["ETA"]) in need for i in t["Inbound"]),
                                "필요일=ETA 없음")


if __name__ == "__main__":
    unittest.main()
