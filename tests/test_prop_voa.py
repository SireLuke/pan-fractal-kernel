"""Development tests for prop_voa.py.

These exercise floors 0-3 only (the numbers hand-checked in the spec) and the
checker's failure behaviour. They are NOT the preregistered run: floors 4-5,
the full C1-C3 verdicts and the controls at full depth are produced only by
`python prop_voa.py --authorized` once the run is authorized.

Run:  python -m unittest test_prop_voa -v
"""
import json
import unittest

import prop_voa as pv

MAXF = 3


class TestBase(unittest.TestCase):
    def test_leech_shells(self):
        self.assertEqual(
            pv.leech_shells(5),
            (1, 0, 196_560, 16_773_120, 398_034_000, 4_629_381_120))

    def test_digest_stable_and_sensitive(self):
        b = pv.build_base()
        self.assertEqual(b.digest(), pv.build_base().digest())
        shells = list(b.shells)
        shells[2] += 2
        self.assertNotEqual(b.digest(), pv.Base(shells=tuple(shells)).digest())


class TestClasses(unittest.TestCase):
    def setUp(self):
        self.base = pv.build_base()
        self.classes = pv.build_classes(self.base, MAXF, pv.Budget())
        self.agg = pv.aggregate_by_floor(self.base, MAXF)
        self.by_key = {c.key(): c.mult for c in self.classes}

    def test_floor2_classes(self):
        self.assertEqual(self.by_key[(2, "U", 0, (1, 1))], 300)
        self.assertEqual(self.by_key[(2, "U", 2, ())], 98_280)
        self.assertEqual(self.by_key[(2, "T", None, (1,))], 98_304)

    def test_floor3_classes(self):
        self.assertEqual(self.by_key[(3, "U", 0, (2, 1))], 576)
        self.assertEqual(self.by_key[(3, "U", 2, (1,))], 2_358_720)
        self.assertEqual(self.by_key[(3, "U", 3, ())], 8_386_560)
        self.assertEqual(self.by_key[(3, "T", None, (3,))], 98_304)
        self.assertEqual(self.by_key[(3, "T", None, (1, 1, 1))], 10_649_600)

    def test_lambda0_even_only(self):
        for c in self.classes:
            if c.sector == "U" and c.shell == 0:
                self.assertEqual(c.parity, 0)

    def test_c1_floors_0_to_3(self):
        c1 = pv.eval_c1(self.classes, self.agg, MAXF)
        self.assertTrue(c1["pass"], c1)
        for f in range(MAXF + 1):
            row = c1["per_floor"][f]
            self.assertEqual(row["total"], pv.EXPECTED_TOTAL[f])

    def test_c2_strict_vs_extended_floors_0_to_3(self):
        c2 = pv.eval_c2(self.classes, self.base, MAXF, pv.Budget())
        orphans = {(o["floor"], o["sector"], o["shell"], tuple(o["tau"]))
                   for o in c2["strict_orphans"]}
        # lambda=0 {1,1} needs the odd (projected-out) lambda=0 {1}; the
        # twisted {1/2} needs the B2 ground state.
        self.assertEqual(orphans, {(2, "U", 0, (1, 1)), (2, "T", None, (1,))})
        self.assertFalse(c2["strict_pass"])
        self.assertTrue(c2["extended_pass"])
        self.assertTrue(c2["delta_budget_ok"])
        self.assertEqual(c2["max_delta_weight_seen"], 1.0)
        self.assertEqual(c2["d2_shell_seedings"], 2)  # S_2 at floor 2, S_3 at floor 3

    def test_c3_size_is_deterministic(self):
        a = pv.eval_c3(self.classes, MAXF)
        b = pv.eval_c3(self.classes, MAXF)
        self.assertEqual(a["sha256"], b["sha256"])
        self.assertLess(a["serialized_bytes"], pv.C3_MAX_BYTES)


class TestFailureBehaviour(unittest.TestCase):
    def test_budget_class_cap(self):
        with self.assertRaises(pv.BudgetExceeded):
            pv.build_classes(pv.build_base(), MAXF, pv.Budget(max_classes=3))

    def test_budget_depth_cap(self):
        with self.assertRaises(pv.BudgetExceeded):
            pv.build_classes(pv.build_base(), 6, pv.Budget())

    def test_corrupted_census_control_detects(self):
        ctl = pv.corrupted_census_control(pv.Budget(), MAXF)
        self.assertFalse(ctl["c1_pass"])
        self.assertTrue(ctl["control_ok"])
        self.assertIn(2, ctl["failing_floors"])

    def test_permutation_control_detects(self):
        base = pv.build_base()
        classes = pv.build_classes(base, MAXF, pv.Budget())
        agg = pv.aggregate_by_floor(base, MAXF)
        ctl = pv.permutation_control(classes, agg, 3, seed=0)
        self.assertTrue(ctl["control_ok"], ctl)
        self.assertFalse(ctl["floor_c1_pass"])

    def test_cli_refuses_without_authorization(self):
        self.assertEqual(pv.main([]), 2)

    def test_canonical_json_roundtrip(self):
        base = pv.build_base()
        classes = pv.build_classes(base, MAXF, pv.Budget())
        s = pv.canonical_json(pv.table_payload(classes))
        self.assertEqual(json.loads(s), pv.table_payload(classes))


if __name__ == "__main__":
    unittest.main()


class TestStrata(unittest.TestCase):
    def test_strata_record_validates_and_is_not_promotable(self):
        rec = pv.strata_record().validate()
        self.assertFalse(rec.promotion_eligible())
        self.assertEqual(rec.claim_id, "PROP-VOA-001")
