#!/usr/bin/env python3
"""PROP-VOA-001 -- Seed propagation over the Monster VOA floors 0-5.

Status: implements the draft spec (Cosmo's version, 2026-11-23). The spec is
UNREGISTERED and no run is authorized, so the CLI refuses to run the
preregistered audit unless --authorized is passed. Library functions are
importable for development tests (see test_prop_voa.py, floors 0-3 only).

What this module does (plain words)
-----------------------------------
The Monster's moonshine module has a huge number of states at each "floor"
(1, 0, 196,884, 21,493,760, ...). This module describes all of those states
with a short table of *classes*: "pick a Leech-lattice shell, pick a pattern
of oscillator excitations, here is how many states that makes". It then
checks, exactly, that the table adds up to the known counts, that each class
can be reached from a class one floor lower, and how small the table is
compared with the number of states it describes.

Fences (from the spec): constructs no states, no Griess product, no
characters, no group action. The Menger face-graph plays no role; only the
engineering discipline (immutable base + small deltas + hard budgets +
per-level audit) is borrowed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from dataclasses import dataclass, replace
from math import comb
from typing import Dict, Iterator, List, Optional, Sequence, Set, Tuple

# --------------------------------------------------------------------------
# Constants (spec: Objects / Preregistered claims)
# --------------------------------------------------------------------------
COLORS = 24                 # B2: oscillator colors
TWISTED_GROUND_DIM = 4096   # B2: twisted ground space dimension (weight 3/2)
MAX_FLOOR = 5

# C1 literals from the spec (PR #197 census), as (untwisted, twisted).
EXPECTED_SPLIT: Dict[int, Tuple[int, int]] = {
    0: (1, 0),
    1: (0, 0),
    2: (98_580, 98_304),
    3: (10_745_856, 10_747_904),
    4: (432_155_586, 432_144_384),
    5: (10_122_903_552, 10_122_952_704),
}
EXPECTED_TOTAL: Dict[int, int] = {
    0: 1,
    1: 0,
    2: 196_884,
    3: 21_493_760,
    4: 864_299_970,
    5: 20_245_856_256,
}
assert all(sum(EXPECTED_SPLIT[f]) == EXPECTED_TOTAL[f] for f in EXPECTED_TOTAL)

C3_MAX_BYTES = 65_536
C3_MIN_STATES_PER_BYTE = 3 * 10**5


class BudgetExceeded(Exception):
    """A hard budget was blown. Recorded as a failure, never retuned."""


@dataclass(frozen=True)
class Budget:
    max_classes: int = 512      # total classes across floors 0-5
    max_depth: int = 5          # floors
    max_delta_weight: int = 1   # one oscillator quantum = one unit of weight


# --------------------------------------------------------------------------
# Integer power-series helpers (independent of the class enumeration)
# --------------------------------------------------------------------------
def _mul(a: Sequence[int], b: Sequence[int], n: int) -> List[int]:
    a = list(a[: n + 1])
    b = list(b[: n + 1])
    out = [0] * (n + 1)
    for i, ai in enumerate(a):
        if ai == 0:
            continue
        for j, bj in enumerate(b):
            if i + j > n:
                break
            out[i + j] += ai * bj
    return out


def _sigma3(n: int) -> int:
    return sum(d ** 3 for d in range(1, n + 1) if n % d == 0)


def leech_shells(max_k: int) -> Tuple[int, ...]:
    """S_k = #{lambda in Leech : norm^2 = 2k}, k=0..max_k, from the theta
    series E_4^3 - 720*Delta (computed here, not imported)."""
    n = max_k
    e4 = [1] + [240 * _sigma3(i) for i in range(1, n + 1)]
    e4_cubed = _mul(_mul(e4, e4, n), e4, n)
    prod = [1] + [0] * n            # prod_m (1 - q^m)^24
    for m in range(1, n + 1):
        for _ in range(COLORS):
            for i in range(n, m - 1, -1):
                prod[i] -= prod[i - m]
    shells = []
    for k in range(n + 1):
        delta_k = prod[k - 1] if k >= 1 else 0   # Delta = q * prod
        shells.append(e4_cubed[k] - 720 * delta_k)
    return tuple(shells)


def _inv_product(n: int, parts: Sequence[int], sign: int) -> List[int]:
    """Series of prod_{m in parts} (1 - sign*q^m)^(-24) up to q^n.
    sign=+1 counts oscillator states; sign=-1 weights each mode by -1."""
    s = [1] + [0] * n
    for m in parts:
        if m > n:
            continue
        for _ in range(COLORS):
            if sign == +1:
                for i in range(m, n + 1):
                    s[i] += s[i - m]
            else:
                for i in range(m, n + 1):
                    s[i] -= s[i - m]
    return s


# --------------------------------------------------------------------------
# Base (immutable, content-addressed)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Base:
    shells: Tuple[int, ...]               # B1: S_0..S_5
    colors: int = COLORS                  # B2
    twisted_ground_dim: int = TWISTED_GROUND_DIM
    twisted_ground_weight: str = "3/2"

    def canonical(self) -> str:
        return canonical_json({
            "shells": list(self.shells),
            "colors": self.colors,
            "twisted_ground_dim": self.twisted_ground_dim,
            "twisted_ground_weight": self.twisted_ground_weight,
        })

    def digest(self) -> str:
        return hashlib.sha256(self.canonical().encode("ascii")).hexdigest()


def build_base() -> Base:
    return Base(shells=leech_shells(MAX_FLOOR))


# --------------------------------------------------------------------------
# State classes
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class StateClass:
    """(sector, shell k, oscillator partition type tau, parity p) + multiplicity.

    sector 'U' (untwisted): tau = integer modes, shell = k, weight = k + sum(tau).
    sector 'T' (twisted):   tau = DOUBLED half-integer modes (odd integers
                            2r), shell = None, weight = 3/2 + sum(tau)/2.
    parity = (number of oscillator modes) mod 2.
    """
    floor: int
    sector: str
    shell: Optional[int]
    tau: Tuple[int, ...]
    parity: int
    mult: int

    def key(self) -> Tuple[int, str, Optional[int], Tuple[int, ...]]:
        return (self.floor, self.sector, self.shell, self.tau)

    def as_row(self) -> dict:
        return {"floor": self.floor, "sector": self.sector, "shell": self.shell,
                "tau": list(self.tau), "parity": self.parity, "mult": self.mult}


def partitions(m: int, max_part: Optional[int] = None,
               odd_only: bool = False) -> Iterator[Tuple[int, ...]]:
    if max_part is None:
        max_part = m
    if m == 0:
        yield ()
        return
    for p in range(min(m, max_part), 0, -1):
        if odd_only and p % 2 == 0:
            continue
        for rest in partitions(m - p, p, odd_only):
            yield (p,) + rest


def osc_mult(tau: Sequence[int]) -> int:
    """Stars-and-bars with symmetry: c copies of one mode over 24 colors is a
    multiset of size c from 24 colors = C(23 + c, c)."""
    out = 1
    for _, c in Counter(tau).items():
        out *= comb(COLORS - 1 + c, c)
    return out


def build_classes(base: Base, max_floor: int, budget: Budget) -> List[StateClass]:
    if max_floor > budget.max_depth:
        raise BudgetExceeded(f"depth {max_floor} > max_depth {budget.max_depth}")
    if len(base.shells) < max_floor + 1:
        raise ValueError("base has too few shells for requested floors")
    classes: List[StateClass] = []

    def add(c: StateClass) -> None:
        classes.append(c)
        if len(classes) > budget.max_classes:
            raise BudgetExceeded(
                f"class count {len(classes)} > max_classes {budget.max_classes}")

    for n in range(max_floor + 1):
        # Untwisted: k + |tau| = n
        for k in range(n + 1):
            s_k = base.shells[k]
            if s_k == 0:
                continue
            for tau in partitions(n - k):
                parity = len(tau) % 2
                if k == 0:
                    if parity != 0:          # orbifold projection: lambda=0 even only
                        continue
                    shell_mult = base.shells[0]
                    assert shell_mult == 1
                else:
                    if s_k % 2:
                        raise ValueError(f"S_{k} odd: antipodal pairing broken")
                    shell_mult = s_k // 2    # one invariant per antipodal pair
                add(StateClass(n, "U", k, tau, parity, shell_mult * osc_mult(tau)))
        # Twisted: 3/2 + |tau| = n, tau = odd parts summing to 2n-3
        if n >= 2:
            for tau in partitions(2 * n - 3, odd_only=True):
                assert len(tau) % 2 == 1
                add(StateClass(n, "T", None, tau, 1,
                               base.twisted_ground_dim * osc_mult(tau)))
    return classes


# --------------------------------------------------------------------------
# Aggregate path (independent of the class enumeration)
# --------------------------------------------------------------------------
def aggregate_by_floor(base: Base, max_floor: int) -> Dict[int, Tuple[int, int]]:
    """Generating-function counts: U_n = (sum_k S_k P24[n-k] + C[n]) / 2 and
    T_n = 4096 * odd-mode-count states at x^(2n-3), x = q^(1/2)."""
    n = max_floor
    p24 = _inv_product(n, range(1, n + 1), +1)
    c24 = _inv_product(n, range(1, n + 1), -1)
    n2 = max(2 * n - 3, 0)
    odd_parts = [j for j in range(1, n2 + 1, 2)]
    a = _inv_product(n2, odd_parts, +1)
    b = _inv_product(n2, odd_parts, -1)
    out: Dict[int, Tuple[int, int]] = {}
    for f in range(n + 1):
        raw = sum(base.shells[k] * p24[f - k] for k in range(f + 1)) + c24[f]
        if raw % 2:
            raise ValueError(f"floor {f}: untwisted aggregate not even")
        u = raw // 2
        t = 0
        if f >= 2:
            diff = a[2 * f - 3] - b[2 * f - 3]
            if diff % 2:
                raise ValueError(f"floor {f}: twisted odd-count not even")
            t = base.twisted_ground_dim * (diff // 2)
        out[f] = (u, t)
    return out


# --------------------------------------------------------------------------
# Canonical serialization (C3)
# --------------------------------------------------------------------------
def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def table_payload(classes: Sequence[StateClass]) -> List[dict]:
    return [c.as_row() for c in sorted(
        classes, key=lambda c: (c.floor, c.sector, -1 if c.shell is None else c.shell, c.tau))]


# --------------------------------------------------------------------------
# C1 -- exactness
# --------------------------------------------------------------------------
def check_floor(classes: Sequence[StateClass], f: int,
                agg: Dict[int, Tuple[int, int]]) -> dict:
    u = sum(c.mult for c in classes if c.floor == f and c.sector == "U")
    t = sum(c.mult for c in classes if c.floor == f and c.sector == "T")
    eu, et = EXPECTED_SPLIT[f]
    au, at = agg[f]
    ok_expected = (u, t) == (eu, et) and u + t == EXPECTED_TOTAL[f]
    ok_aggregate = (u, t) == (au, at)
    return {
        "floor": f, "untwisted": u, "twisted": t, "total": u + t,
        "expected_untwisted": eu, "expected_twisted": et,
        "expected_total": EXPECTED_TOTAL[f],
        "aggregate_untwisted": au, "aggregate_twisted": at,
        "matches_expected": ok_expected, "matches_aggregate": ok_aggregate,
        "pass": ok_expected and ok_aggregate,
    }


def eval_c1(classes: Sequence[StateClass], agg: Dict[int, Tuple[int, int]],
            max_floor: int) -> dict:
    rows = [check_floor(classes, f, agg) for f in range(max_floor + 1)]
    return {"per_floor": rows, "pass": all(r["pass"] for r in rows)}


# --------------------------------------------------------------------------
# C2 -- closure under D1 / D2
# --------------------------------------------------------------------------
def _sorted_desc(parts: Sequence[int]) -> Tuple[int, ...]:
    return tuple(sorted(parts, reverse=True))


def untwisted_sources(tau: Tuple[int, ...]) -> Set[Tuple[int, ...]]:
    """tau' at one floor below from which tau is a single D1 step:
    adjoin alpha_-1 (remove a 1) or raise one mode m-1 -> m (lower a part)."""
    src: Set[Tuple[int, ...]] = set()
    if 1 in tau:
        parts = list(tau)
        parts.remove(1)
        src.add(_sorted_desc(parts))
    for m in set(tau):
        if m >= 2:
            parts = list(tau)
            parts.remove(m)
            parts.append(m - 1)
            src.add(_sorted_desc(parts))
    return src


def twisted_sources(tau: Tuple[int, ...]) -> Set[Tuple[int, ...]]:
    """Twisted D1 (doubled-mode units, +2 = one unit of weight):
    raise one half-integer mode r -> r+1 (odd part o -> o+2), or adjoin a
    PAIR of 1/2-modes (two half-quanta = one unit of weight). The pair step is
    this module's reading of 'the corresponding half-integer step'."""
    src: Set[Tuple[int, ...]] = set()
    for o in set(tau):
        if o >= 3:
            parts = list(tau)
            parts.remove(o)
            parts.append(o - 2)
            src.add(_sorted_desc(parts))
    if tau.count(1) >= 2:
        parts = list(tau)
        parts.remove(1)
        parts.remove(1)
        src.add(_sorted_desc(parts))
    return src


def _weight_x2(c_sector: str, shell: Optional[int], tau: Tuple[int, ...]) -> int:
    """Twice the weight, so everything is an integer."""
    if c_sector == "U":
        return 2 * ((shell or 0) + sum(tau))
    return 3 + sum(tau)


def eval_c2(classes: Sequence[StateClass], base: Base, max_floor: int,
            budget: Budget) -> dict:
    table_keys = {c.key() for c in classes}
    strict_orphans: List[dict] = []
    extended_orphans: List[dict] = []
    seedings = 0
    propagated = 0
    max_delta_x2 = 0
    for c in classes:
        if not (1 <= c.floor <= max_floor):
            continue
        # D2: shell seeding (tau empty, k == floor), counted separately.
        if c.sector == "U" and c.tau == () and c.shell == c.floor:
            seedings += 1
            continue
        srcs = (untwisted_sources(c.tau) if c.sector == "U"
                else twisted_sources(c.tau))
        for s in srcs:
            d = _weight_x2(c.sector, c.shell, c.tau) - _weight_x2(c.sector, c.shell, s)
            max_delta_x2 = max(max_delta_x2, d)
        surviving = [s for s in srcs if (c.floor - 1, c.sector, c.shell, s) in table_keys]
        if surviving:
            propagated += 1
        else:
            strict_orphans.append(c.as_row())
        # Extended (Fock) reading: the source may be a projected-out class
        # (e.g. an odd-parity lambda=0 state); only the twisted ground-state
        # seed from B2 is added, as a declared extension to D2.
        b2_seed = c.sector == "T" and c.floor == 2 and c.tau == (1,)
        if not srcs and not b2_seed:
            extended_orphans.append(c.as_row())
    delta_ok = max_delta_x2 <= 2 * budget.max_delta_weight
    return {
        "reading_primary": "strict (literal spec: sources must be surviving classes)",
        "strict_orphans": strict_orphans,
        "strict_pass": not strict_orphans,
        "extended_reading": ("Fock sources allowed (projected-out intermediates) "
                             "+ twisted B2 seed at floor 2"),
        "extended_orphans": extended_orphans,
        "extended_pass": not extended_orphans,
        "d2_shell_seedings": seedings,
        "classes_with_d1_preimage_strict": propagated,
        "max_delta_weight_seen": max_delta_x2 / 2,
        "delta_budget_ok": delta_ok,
        "pass": (not strict_orphans) and delta_ok,
    }


# --------------------------------------------------------------------------
# C3 -- compression
# --------------------------------------------------------------------------
def eval_c3(classes: Sequence[StateClass], max_floor: int) -> dict:
    blob = canonical_json(table_payload(classes)).encode("ascii")
    size = len(blob)
    floor_total = sum(c.mult for c in classes if c.floor == max_floor)
    spb = floor_total / size if size else float("inf")
    return {
        "serialized_bytes": size,
        "sha256": hashlib.sha256(blob).hexdigest(),
        "states_at_top_floor": floor_total,
        "states_per_byte": spb,
        "size_ok": size <= C3_MAX_BYTES,
        "describes_expected_states": floor_total == EXPECTED_TOTAL.get(max_floor),
        "ratio_ok": spb >= C3_MIN_STATES_PER_BYTE,
        "pass": (size <= C3_MAX_BYTES and spb >= C3_MIN_STATES_PER_BYTE
                 and floor_total == EXPECTED_TOTAL.get(max_floor)),
    }


# --------------------------------------------------------------------------
# Controls (part of the run, not optional)
# --------------------------------------------------------------------------
def corrupted_census_control(budget: Budget, max_floor: int) -> dict:
    """S_2 perturbed by +2. The audit must FAIL C1; if it passes the checker
    is broken and the run is void."""
    base = build_base()
    shells = list(base.shells)
    shells[2] += 2
    bad = replace(base, shells=tuple(shells))
    classes = build_classes(bad, max_floor, budget)
    c1 = eval_c1(classes, aggregate_by_floor(bad, max_floor), max_floor)
    return {"perturbation": "S_2 += 2", "c1_pass": c1["pass"],
            "failing_floors": [r["floor"] for r in c1["per_floor"] if not r["pass"]],
            "control_ok": not c1["pass"]}


def permutation_control(classes: Sequence[StateClass], agg: Dict[int, Tuple[int, int]],
                        floor: int, seed: int) -> dict:
    """Randomly permute multiplicities across the classes of one floor. Sums
    within a sector are permutation-invariant, so the shuffle is redrawn
    (seeded, counted) until a multiplicity crosses sectors and the sector
    split changes; C1 must then FAIL for that floor."""
    rng = random.Random(seed)
    idx = [i for i, c in enumerate(classes) if c.floor == floor]
    mults = [classes[i].mult for i in idx]
    for draw in range(1, 1001):
        perm = mults[:]
        rng.shuffle(perm)
        shuffled = list(classes)
        for i, m in zip(idx, perm):
            shuffled[i] = replace(classes[i], mult=m)
        if check_floor(shuffled, floor, agg)["total"] != EXPECTED_TOTAL[floor]:
            continue  # cannot happen (sum invariant); guard only
        u = sum(c.mult for c in shuffled if c.floor == floor and c.sector == "U")
        if (u, EXPECTED_TOTAL[floor] - u) == EXPECTED_SPLIT[floor]:
            continue  # split unchanged -> vacuous draw, redraw
        row = check_floor(shuffled, floor, agg)
        return {"floor": floor, "seed": seed, "draws": draw,
                "floor_c1_pass": row["pass"], "control_ok": not row["pass"]}
    return {"floor": floor, "seed": seed, "draws": 1000,
            "floor_c1_pass": None, "control_ok": False,
            "note": "no non-vacuous permutation found"}


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------
def run(seed: int = 0, permute_floor: int = 3, max_floor: int = MAX_FLOOR,
        budget: Optional[Budget] = None) -> dict:
    budget = budget or Budget()
    base = build_base()
    result: dict = {
        "spec": "PROP-VOA-001 (draft, Cosmo, 2026-11-23)",
        "base_digest": base.digest(),
        "base": json.loads(base.canonical()),
        "budget": {"max_classes": budget.max_classes, "max_depth": budget.max_depth,
                   "max_delta_weight": budget.max_delta_weight},
        "budget_failures": [],
    }
    try:
        classes = build_classes(base, max_floor, budget)
    except BudgetExceeded as exc:
        result["budget_failures"].append(str(exc))
        result["verdicts"] = {"C1": "FAIL (budget)", "C2": "FAIL (budget)",
                              "C3": "FAIL (budget)"}
        result["run_void"] = False
        return result
    agg = aggregate_by_floor(base, max_floor)
    c1 = eval_c1(classes, agg, max_floor)
    c2 = eval_c2(classes, base, max_floor, budget)
    c3 = eval_c3(classes, max_floor)
    if not c2["delta_budget_ok"]:
        result["budget_failures"].append("max_delta_weight exceeded")
    ctl_census = corrupted_census_control(budget, max_floor)
    ctl_perm = permutation_control(classes, agg, permute_floor, seed)
    result.update({
        "class_count": len(classes),
        "table": table_payload(classes),
        "C1": c1, "C2": c2, "C3": c3,
        "controls": {"corrupted_census": ctl_census, "permutation": ctl_perm},
        "verdicts": {"C1": "PASS" if c1["pass"] else "FAIL",
                     "C2": "PASS" if c2["pass"] else "FAIL",
                     "C3": "PASS" if c3["pass"] else "FAIL"},
        "serialized_size_bytes": c3["serialized_bytes"],
        "run_void": not (ctl_census["control_ok"] and ctl_perm["control_ok"]),
    })
    return result


def strata_record(seed: int = 20261124):
    """STRATA evidence record (abom_v8.strata schema). No run has been made."""
    from abom_v8.strata import StrataDimension, StrataEvidenceRecord
    return StrataEvidenceRecord(
        protocol="STRATA-0.1",
        claim_id="PROP-VOA-001",
        hypothesis=("The FLM state space of V^natural, floors 0-5, is described exactly by a "
                    "small class table (sector, shell, oscillator partition, parity) that is "
                    "closed under floor-to-floor propagation and reproduces the PR #197 census."),
        evidence_level="analogy",
        seed=seed,
        dimensions=(
            StrataDimension("exactness_C1", "not_tested", "Implemented; floors 0-3 smoke-tested only, registered run not made."),
            StrataDimension("closure_C2", "not_tested", "Implemented with strict and extended readings; two floor-2 orphans expected under the strict reading."),
            StrataDimension("compression_C3", "not_tested", "Implemented; serialized size not yet recorded."),
            StrataDimension("controls", "not_tested", "Corrupted census and permutation controls implemented; not run at full depth."),
            StrataDimension("independent_version_reconciliation", "not_tested", "No independent (Veldora) version exists yet."),
            StrataDimension("formal_verification", "not_tested", "formal/PAN/Specs/PropVOA001.lean written; not compiled locally, CI lean-formal builds it."),
        ),
        limitations=(
            "Constructs no states, no Griess product, no characters, no group action.",
            "Menger face-graph plays no role; only the base+delta+budget discipline is borrowed.",
            "Spec is unregistered; no run is authorized. NAHT parameters were not supplied.",
            "Twisted D1 and the C2 reading are implementation choices the spec leaves open.",
        ),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--authorized", action="store_true",
                    help="confirm Lucas has authorized the preregistered run")
    ap.add_argument("--out", default="prop_voa_results.json")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--permute-floor", type=int, default=3)
    args = ap.parse_args(argv)
    if not args.authorized:
        print("PROP-VOA-001 is unregistered and no run is authorized. "
              "Re-run with --authorized once Lucas gives the go-ahead "
              "(and discrepancies with any independent version are reconciled).",
              file=sys.stderr)
        return 2
    res = run(seed=args.seed, permute_floor=args.permute_floor)
    with open(args.out, "w", encoding="ascii") as fh:
        fh.write(canonical_json(res) + "\n")
    print(json.dumps(res.get("verdicts", {}), indent=2))
    if res["budget_failures"]:
        print("budget failure(s):", res["budget_failures"], file=sys.stderr)
        return 1
    if res["run_void"]:
        print("RUN VOID: a control failed to behave as required.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
