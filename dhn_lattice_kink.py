"""DHN-LAT-001 -- one-loop kink mass from lattice zero-point differences.

Implements docs/specs/DHN-LAT-001.md (DRAFT, Cosmo, 2026-11-24). Not run: the
CLI needs --authorized. Library functions are importable for tests.

Plain words: a "kink" is a wall between two vacuum states of a 1+1D field.
Quantum vibrations around the wall shift its mass slightly. On a finite chain
we can list every vibration frequency around the wall and around the empty
vacuum, subtract matching lists, and add up half the differences. This is the
textbook Dashen-Hasslacher-Neveu (1974) recipe; passing is a benchmark of the
house's spectral machinery, not a measurement of nature.

Model (lambda = 1/2, v = 1): V(phi) = (lambda/4)(phi^2 - 1)^2, meson mass 1,
classical kink mass 2/3, continuum fluctuation spectrum with a zero mode, a
shape mode at omega^2 = 3/4 and a continuum from 1.

Lattice: sites n = 1..N, spacing a, L = N*a. Kink sector phi_0 = -1,
phi_{N+1} = +1; vacuum sector phi_0 = phi_{N+1} = +1. Fluctuation operator
(both sectors): H = tridiag(-1, 2, -1)/a^2 + diag(lambda (3 phi_n^2 - 1)).
Discrete energy: E = sum_{n=0}^{N} (phi_{n+1} - phi_n)^2 / (2a) + a sum V(phi_n).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Dict, List, Optional, Sequence

import numpy as np

LAMBDA = 0.5
M_CL_EXACT = 2.0 / 3.0
SHAPE_MODE_OMEGA2 = 0.75
SPACING_SCAN = ((40.0, 1.0), (40.0, 0.5), (40.0, 0.25), (40.0, 0.125))   # (L, a)
BOX_SCAN = ((20.0, 0.25), (40.0, 0.25), (80.0, 0.25))
REFINEMENT = (40.0, 1.0 / 16.0)


def n_sites(L: float, a: float) -> int:
    n = round(L / a)
    if abs(n * a - L) > 1e-9:
        raise ValueError("L must be an integer multiple of a")
    return int(n)


def sites(N: int, a: float) -> np.ndarray:
    """Sites 1..N centred on x = 0."""
    return (np.arange(1, N + 1) - (N + 1) / 2.0) * a


def potential(phi: np.ndarray, lam: float = LAMBDA) -> np.ndarray:
    return 0.25 * lam * (phi * phi - 1.0) ** 2


def lattice_energy(phi: np.ndarray, a: float, left: float, right: float,
                   lam: float = LAMBDA) -> float:
    ext = np.concatenate(([left], phi, [right]))
    kinetic = np.sum(np.diff(ext) ** 2) / (2.0 * a)
    return float(kinetic + a * np.sum(potential(phi, lam)))


def _gradient(phi, a, left, right, lam):
    ext = np.concatenate(([left], phi, [right]))
    lap = (ext[:-2] - 2.0 * ext[1:-1] + ext[2:]) / a
    return -lap + a * lam * phi * (phi * phi - 1.0)


def _hessian(phi, a, lam):
    n = phi.size
    h = np.zeros((n, n))
    idx = np.arange(n)
    h[idx, idx] = 2.0 / a + a * lam * (3.0 * phi * phi - 1.0)
    h[idx[:-1], idx[:-1] + 1] = -1.0 / a
    h[idx[1:], idx[1:] - 1] = -1.0 / a
    return h


def minimize_profile(N: int, a: float, left: float, right: float,
                     center: float = 0.0, lam: float = LAMBDA,
                     tol: float = 1e-12, max_iter: int = 200) -> dict:
    """Damped Newton on the discrete energy, seeded at tanh((x - center)/2)
    (exact continuum kink for lambda = 1/2) with the sign of the boundary
    data. Returns the profile, the energy and the residual."""
    x = sites(N, a)
    sign = 1.0 if right > left else -1.0
    phi = sign * np.tanh((x - center) * math.sqrt(lam / 2.0))
    if left == right:
        phi = np.full(N, left)
    e = lattice_energy(phi, a, left, right, lam)
    for it in range(max_iter):
        g = _gradient(phi, a, left, right, lam)
        if np.max(np.abs(g)) < tol:
            break
        h = _hessian(phi, a, lam)
        try:
            step = np.linalg.solve(h, -g)
        except np.linalg.LinAlgError:
            step = -g
        t = 1.0
        while t > 1e-6:
            trial = phi + t * step
            e_trial = lattice_energy(trial, a, left, right, lam)
            if e_trial <= e + 1e-14 * abs(e):
                break
            t *= 0.5
        phi, e = phi + t * step, lattice_energy(phi + t * step, a, left, right, lam)
    resid = float(np.max(np.abs(_gradient(phi, a, left, right, lam))))
    return {"phi": phi, "energy": e, "residual": resid, "iterations": it + 1}


def fluctuation_eigs(phi: np.ndarray, a: float, lam: float = LAMBDA) -> np.ndarray:
    """Eigenvalues omega^2 of H = tridiag(-1,2,-1)/a^2 + diag(lam(3phi^2-1))."""
    n = phi.size
    h = np.zeros((n, n))
    idx = np.arange(n)
    h[idx, idx] = 2.0 / a ** 2 + lam * (3.0 * phi * phi - 1.0)
    h[idx[:-1], idx[:-1] + 1] = -1.0 / a ** 2
    h[idx[1:], idx[1:] - 1] = -1.0 / a ** 2
    return np.linalg.eigvalsh(h)


def zero_point_sum(eigs: np.ndarray) -> float:
    return float(0.5 * np.sum(np.sqrt(np.clip(eigs, 0.0, None))))


def run_point(L: float, a: float, center: float = 0.0,
              left: float = -1.0, right: float = 1.0) -> dict:
    N = n_sites(L, a)
    kink = minimize_profile(N, a, left, right, center)
    vac_right = minimize_profile(N, a, 1.0, 1.0)
    ek = fluctuation_eigs(kink["phi"], a)
    ev = fluctuation_eigs(vac_right["phi"], a)
    dm = zero_point_sum(ek) - zero_point_sum(ev)
    return {
        "N": N, "a": a, "L": L,
        "M_cl_lat": kink["energy"], "kink_residual": kink["residual"],
        "kink_omega2_lowest5": [float(v) for v in ek[:5]],
        "vac_omega2_lowest5": [float(v) for v in ev[:5]],
        "delta_M_lat": dm,
    }


# --------------------------------------------------------------------------
# Claims
# --------------------------------------------------------------------------
def eval_c1(points_L: Sequence[dict]) -> dict:
    """Exactly one kink eigenvalue < 0.05 everywhere; omega0^2 decreases with
    L at fixed a (box scan); vacuum has none below 1 - 1e-6."""
    per = []
    for p in points_L:
        n_low = sum(1 for v in p["kink_omega2_lowest5"] if v < 0.05)
        per.append({"L": p["L"], "a": p["a"], "n_below_0.05": n_low,
                    "omega0_sq": p["kink_omega2_lowest5"][0],
                    "vac_min": p["vac_omega2_lowest5"][0]})
    box = sorted([r for r in per if r["a"] == 0.25], key=lambda r: r["L"])
    decreasing = all(box[i]["omega0_sq"] > box[i + 1]["omega0_sq"] for i in range(len(box) - 1))
    ok = (all(r["n_below_0.05"] == 1 for r in per)
          and all(r["vac_min"] >= 1.0 - 1e-6 for r in per) and decreasing)
    return {"per_point": per, "omega0_decreases_with_L": decreasing, "pass": ok}


def eval_c2(spacing_points: Sequence[dict]) -> dict:
    pts = sorted(spacing_points, key=lambda p: -p["a"])
    errs = [abs(p["kink_omega2_lowest5"][1] - SHAPE_MODE_OMEGA2) for p in pts]
    n_between = [sum(1 for v in p["kink_omega2_lowest5"] if 0.05 <= v < 1.0) for p in pts]
    at_eighth = next(e for p, e in zip(pts, errs) if p["a"] == 0.125)
    return {"a": [p["a"] for p in pts], "abs_err": errs, "shape_modes_found": n_between,
            "decreasing": all(errs[i] > errs[i + 1] for i in range(len(errs) - 1)),
            "within_0.02_at_a_1_8": at_eighth < 0.02,
            "pass": (all(n == 1 for n in n_between)
                     and all(errs[i] > errs[i + 1] for i in range(len(errs) - 1))
                     and at_eighth < 0.02)}


def eval_c3(spacing_points: Sequence[dict]) -> dict:
    p = next(q for q in spacing_points if q["a"] == 0.125 and q["L"] == 40.0)
    err = abs(p["M_cl_lat"] - M_CL_EXACT)
    return {"M_cl_lat": p["M_cl_lat"], "abs_err": err, "pass": err < 0.01}


def eval_c4(all_points: Sequence[dict], spacing_points: Sequence[dict]) -> dict:
    neg = all(p["delta_M_lat"] < 0 for p in all_points)
    sp = sorted(spacing_points, key=lambda p: -p["a"])
    d = [p["delta_M_lat"] for p in sp]
    coarse = abs(d[0] - d[1])
    fine = abs(d[-2] - d[-1])
    return {"table": [{"a": p["a"], "L": p["L"], "delta_M_lat": p["delta_M_lat"]}
                      for p in all_points],
            "all_negative": neg,
            "variation_coarsest_two": coarse, "variation_finest_two": fine,
            "converging": fine < coarse,
            "pass": neg and fine < coarse}


def eval_c5() -> dict:
    base = run_point(40.0, 0.25)
    anti = run_point(40.0, 0.25, left=1.0, right=-1.0)
    shifted = run_point(40.0, 0.25, center=3.0)
    a_ok = abs(anti["delta_M_lat"] - base["delta_M_lat"]) < 1e-9
    rel = abs(shifted["delta_M_lat"] - base["delta_M_lat"]) / abs(base["delta_M_lat"])
    N = n_sites(40.0, 0.25)
    v1 = minimize_profile(N, 0.25, 1.0, 1.0)["phi"]
    v2 = minimize_profile(N, 0.25, -1.0, -1.0)["phi"]
    null = abs(zero_point_sum(fluctuation_eigs(v1, 0.25))
               - zero_point_sum(fluctuation_eigs(v2, 0.25)))
    return {"antikink_diff": abs(anti["delta_M_lat"] - base["delta_M_lat"]),
            "displaced_rel_diff": rel, "vacuum_null": null,
            "a_pass": a_ok, "b_pass": rel < 0.01, "c_pass": null < 1e-9,
            "pass": a_ok and rel < 0.01 and null < 1e-9}


def run(include_refinement: bool = True) -> dict:
    grid = list(dict.fromkeys(SPACING_SCAN + BOX_SCAN))
    if include_refinement:
        grid.append(REFINEMENT)
    points = {(L, a): run_point(L, a) for (L, a) in grid}
    spacing = [points[k] for k in SPACING_SCAN]
    box = [points[k] for k in BOX_SCAN]
    allp = list(points.values())
    c1 = eval_c1(box + spacing)
    c2, c3 = eval_c2(spacing), eval_c3(spacing)
    c4, c5 = eval_c4(allp, spacing), eval_c5()
    return {
        "spec": "DHN-LAT-001 (draft, Cosmo, 2026-11-24)",
        "grid_points": allp,
        "C1": c1, "C2": c2, "C3": c3, "C4": c4, "C5": c5,
        "verdicts": {k: ("PASS" if v["pass"] else "FAIL")
                     for k, v in (("C1", c1), ("C2", c2), ("C3", c3), ("C4", c4), ("C5", c5))},
        "stage2": "gated: continuum matching needs the DHN value pinned from the paper first",
    }


def strata_record(seed: int = 20261124):
    from abom_v8.strata import StrataDimension, StrataEvidenceRecord
    return StrataEvidenceRecord(
        protocol="STRATA-0.1",
        claim_id="DHN-LAT-001",
        hypothesis=("Lattice zero-point differences around a phi^4 kink reproduce the "
                    "textbook zero mode, shape mode and classical mass, and give a "
                    "negative one-loop mass shift that converges under refinement."),
        evidence_level="software-smoke-test",
        seed=seed,
        dimensions=(
            StrataDimension("spectral_witnesses", "not_tested", "C1-C3 implemented; registered run not made."),
            StrataDimension("dhn_sum_sign_and_convergence", "not_tested", "C4 implemented; not run."),
            StrataDimension("controls", "not_tested", "C5 antikink, displaced kink, vacuum null implemented; not run."),
            StrataDimension("formal_verification", "not_tested",
                            "formal/PAN/Specs/DHN001.lean: thin integer-scaled identities written; not compiled locally, CI lean-formal builds it."),
        ),
        limitations=(
            "1+1D toy scalar on a lattice; no physical vacuum energy is measured.",
            "The bare sum diverges logarithmically as a -> 0 without the tadpole counterterm.",
            "Stage 2 continuum matching is gated; no literature value is asserted here.",
            "Benchmark only: does not raise any PAN claim's STRATA rung.",
        ),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--authorized", action="store_true",
                    help="confirm Lucas has authorized the run")
    ap.add_argument("--out", default="dhn_lat_001_results.json")
    ap.add_argument("--no-refinement", action="store_true",
                    help="skip the a=1/16, L=40 point (N=640)")
    args = ap.parse_args(argv)
    if not args.authorized:
        print("DHN-LAT-001 is a draft; running it is Lucas's separate call. "
              "Re-run with --authorized.", file=sys.stderr)
        return 2
    res = run(include_refinement=not args.no_refinement)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res["verdicts"], indent=2))
    return 0 if all(v == "PASS" for v in res["verdicts"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
