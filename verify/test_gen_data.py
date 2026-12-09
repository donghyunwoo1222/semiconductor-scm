"""gen_data.py 단위 시험. 실행: python -I verify/test_gen_data.py

기대값은 계약서 9.1·9.2를 시험 안에 다시 적은 것이다(생성기 상수와 독립 대조).
CC-2·CC-3 CountDate=2026-12-06은 계약서에 없는 가정값이다.
"""
import contextlib
import csv
import hashlib
import io
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_data as g  # noqa: E402
import spec_calc as sc  # noqa: E402  (읽기만 한다. 파일 산출물을 검증기에 넣어 연결을 확인)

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


def run_spec(inp, out):
    """spec_calc.main을 호출해 (종료 코드, stderr)를 돌려준다."""
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = sc.main([inp, out])
    return rc, err.getvalue()


def out_rows(out, name):
    with open(os.path.join(out, name + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class FileToSpecCalc(unittest.TestCase):
    """생성기가 쓴 파일을 검증기에 넣는 연결 시험(메모리 결과만 보면 파일 결함을 놓친다)."""

    def test_alt_files_headers_rows_and_s0_output(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o1,                 tempfile.TemporaryDirectory() as o0, tempfile.TemporaryDirectory() as gd:
            self.assertEqual(g.main(["alt", "--out", d]), 0)
            t = read_dir(d)
            cm = {(r[0], r[1]): r[2] for r in t["ColumnMap"][1:]}
            for tn in TABLE_NAMES[:8]:
                self.assertEqual(t[tn][0], [cm[(tn, c)] for c in g.COLUMNS[tn]], tn)
                self.assertGreater(len(t[tn]), 1, tn + " 행 없음")
                self.assertTrue(all(any(x for x in r) for r in t[tn][1:]), tn + " 빈 행")
            self.assertGreater(len(t["ColumnMap"]), 1)
            self.assertGreater(len(t["ValueMap"]), 1)
            self.assertEqual(t["Events"][1][3], "CNF")  # 상태 코드가 표준값이 아니다
            self.assertEqual(run_spec(d, o1), (0, ""))
            d02 = next(r for r in out_rows(o1, "LineStatus") if r["DemandID"] == "D-02")
            self.assertEqual(d02["FillCurrent"], "0.5000")  # 계약서 9.2 S0
            # 같은 S0 입력의 표준 스키마 결과와 모든 출력 파일이 같다(이식성)
            g.gen_golden(gd)
            self.assertEqual(run_spec(os.path.join(gd, "S0"), o0), (0, ""))
            self.assertEqual(tree_hash(o1), tree_hash(o0))

    def test_golden_ten_states_run_and_s0_values(self):
        with tempfile.TemporaryDirectory() as gd:
            g.gen_golden(gd)
            for s in STATES:
                with tempfile.TemporaryDirectory() as o:
                    self.assertEqual(run_spec(os.path.join(gd, s), o), (0, ""), s)
                    if s == "S0":
                        ls = {r["DemandID"]: r for r in out_rows(o, "LineStatus")}
                        self.assertEqual(ls["D-02"]["FillCurrent"], "0.5000")
                        self.assertEqual(ls["D-01"]["FillCurrent"], "1.0000")

    def test_random_seeds_run_without_violation_and_hit_rules(self):
        with tempfile.TemporaryDirectory() as root:
            for s in range(1, 11):
                d, o = os.path.join(root, "i%d" % s), os.path.join(root, "o%d" % s)
                g.main(["random", "--seed", str(s), "--out", d])
                self.assertEqual(run_spec(d, o), (0, ""), "seed%d" % s)
                rules = {r["RuleID"] for r in out_rows(o, "DQ_Issues")}
                self.assertLessEqual({"Q04", "Q06"}, rules, "seed%d DQ %s" % (s, rules))


    def test_blank_eta_lot_changes_missing_eta_qty(self):
        """#13: ETA 공란 로트가 주창고·수요 자재라서 모든 seed에서 MissingEtaQty가 0보다 크다."""
        with tempfile.TemporaryDirectory() as root:
            for s in range(1, 11):
                d, o = os.path.join(root, "i%d" % s), os.path.join(root, "o%d" % s)
                g.main(["random", "--seed", str(s), "--out", d])
                self.assertEqual(run_spec(d, o), (0, ""), "seed%d" % s)
                self.assertGreater(sum(int(r["MissingEtaQty"]) for r in out_rows(o, "LineStatus")), 0, "seed%d" % s)


    def test_alt_every_state_equals_standard_state_output(self):
        """#13: 골든 10상태를 대체 스키마로 바꿔 검증기에 넣으면 표준 스키마 결과와 8개 표가 같다."""
        with tempfile.TemporaryDirectory() as root:
            g.gen_golden(os.path.join(root, "gold"))
            for st in STATES:
                d, oa, os_ = (os.path.join(root, x + st) for x in ("a", "oa", "os"))
                self.assertEqual(g.main(["alt", "--state", st, "--out", d]), 0)
                self.assertEqual(run_spec(d, oa), (0, ""), st)
                self.assertEqual(run_spec(os.path.join(root, "gold", st), os_), (0, ""), st)
                self.assertEqual(tree_hash(oa), tree_hash(os_), st)

    def test_big_is_valid_and_runs(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o:
            self.assertEqual(g.main(["big", "--rows", "40", "--seed", "2", "--out", d]), 0)
            self.assertEqual(len(read_dir(d)["Demand"]) - 1, 40)
            self.assertEqual(run_spec(d, o), (0, ""))
        a, b = g.build_big(40, 2), g.build_big(40, 2)
        self.assertEqual(a, b)


    def test_active_option_excess_q05_every_seed(self):
        """#13: 선택된 Expedite가 부족분을 넘기는 경계(Q05 초과 충족)가 모든 seed에 있고 배정은 부족분만큼이다."""
        with tempfile.TemporaryDirectory() as root:
            for s in range(1, 11):
                d, o = os.path.join(root, "i%d" % s), os.path.join(root, "o%d" % s)
                g.main(["random", "--seed", str(s), "--out", d])
                self.assertEqual(run_spec(d, o), (0, ""), "seed%d" % s)
                q5 = [r for r in out_rows(o, "DQ_Issues") if r["RuleID"] == "Q05" and r["RowKey"] == "OPT-05"]
                self.assertEqual(len(q5), 1, "seed%d" % s)
                a = [r for r in out_rows(o, "Allocation") if r["SupplyID"] == "OPT-05"]
                self.assertEqual([r["AllocQty"] for r in a], ["2"], "seed%d" % s)
                with open(os.path.join(d, "ResponseOptions.csv"), encoding="utf-8", newline="") as f:
                    self.assertEqual([r["Qty"] for r in csv.DictReader(f) if r["OptionID"] == "OPT-05"], ["5"], "seed%d" % s)


class CheckRejects(unittest.TestCase):
    def bad(self, table, row, col, val):
        t = g.build_golden("S0")
        t[table][row][col] = val
        with self.assertRaises(AssertionError):
            g.check(t)

    def test_each_violation_kind(self):
        self.bad("Events", 0, "EventID", "EV-B")            # PK 중복
        self.bad("Demand", 0, "Qty", "1.5")                  # 정수 형식
        self.bad("Demand", 0, "NeedDate", "2026/12/09")      # 날짜 형식
        self.bad("Demand", 0, "NeedDate", "2026-13-45")      # 형식은 맞지만 없는 날짜
        self.bad("Inbound", 0, "ETA", "2026-02-30")
        t = g.build_golden("S0")
        t["Events"][0]["Bogus"] = "x"                        # 알 수 없는 열
        with self.assertRaises(AssertionError):
            g.check(t)


class RandomStructure(unittest.TestCase):
    def test_rule_boundaries_by_construction(self):
        for s in range(1, 11):
            with self.subTest(seed=s):
                t = g.build_random(s)
                inv = {(r["PartID"], r["CenterID"]): int(r["OnHandQty"]) - int(r["ReserveQty"])
                       for r in t["Inventory"]}
                opts = t["ResponseOptions"]
                q04 = [o for o in opts if o["OptionType"] == "Transfer" and o["Status"] == "Selected"
                       and int(o["Qty"]) > inv[(o["PartID"], o["SourceCenterID"])]]
                self.assertTrue(q04, "Q04 구조 없음")
                act = [o for o in opts if o["OptionType"] == "Expedite" and o["Status"] == "Selected"]
                self.assertTrue(any(a is not b and (a["EventID"], a["PartID"]) == (b["EventID"], b["PartID"])
                                    for a in act for b in act), "Q06 구조 없음")
                self.assertTrue(any(o["OptionType"] == "Transfer" and o["Status"] == "Received" for o in opts))
                self.assertTrue(any(o["OptionType"] == "Reschedule" and o["Status"] == "Selected" for o in opts))

    def test_same_seed_bytes_identical(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            g.main(["random", "--seed", "7", "--out", a])
            g.main(["random", "--seed", "7", "--out", b])
            self.assertEqual(tree_hash(a), tree_hash(b))


if __name__ == "__main__":
    unittest.main()
