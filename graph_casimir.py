"""GCAS-001 -- spectral vacuum energy of a toy scalar on Gosset and Leech graphs.

Implements docs/specs/GCAS-001.md (DRAFT, Cosmo, 2026-11-24). Not run: the CLI
needs --authorized. Library functions are importable for tests.

    eps_G(m) = (1 / 2N) * sum_i sqrt(lambda_i + m^2)

with lambda_i the Laplacian eigenvalues (k - a_i for a k-regular graph). This
is a finite, exactly computable graph quantity -- not the continuum Casimir
effect and not a measurement of physical zero-point energy.

Plain words: put a vibrating field on a graph. Each vibration mode has an
energy; add up half of every mode's energy and divide by the number of nodes.
Do that for the 240-node Gosset graph, the 196,560-node Leech graph, a ring,
and random graphs of the same size and degree, then see whether the Gosset
graph is the lowest or highest of its random cousins.

Where the inputs come from
--------------------------
* Gosset: the 240 E8 roots from gosset_421.py; adjacency = inner product 1;
  dense numpy diagonalization (240 x 240).
* Leech: the spec points at association-scheme data in an earlier audit that
  is not in this repository. Instead the spectrum is DERIVED here, exactly,
  from design theory: the 196,560 minimal vectors form an antipodal spherical
  11-design with inner products {+-4,+-2,+-1,0} (norm 4). The relation
  "inner product 2" (valency 4600) has eigenvalue 4600*G_j(1/2)/G_j(1) on the
  degree-j harmonic space (G_j = Gegenbauer polynomial for R^24, j <= 5,
  multiplicity dim Harm_j(R^24)); the degree-6 eigenvalue is fixed by
  trace(A) = 0. Hence C2's Sum a^2*mult = N*k is a genuine check, not a
  restatement of the input. If the earlier audit's eigenmatrix becomes
  available, `leech_spectrum` can be cross-checked against it.

Deviation from spec: random 56-regular graphs are drawn by seeded
double-edge swaps from a circulant start, not by the configuration model with
rejection (a simple graph appears with probability ~exp(-(k^2-1)/4) =
exp(-784) at k=56, so rejection sampling cannot finish).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from fractions import Fraction
from math import comb
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from gosset_421 import E8_ROOTS, ROOT_COUNT, NEAREST_NEIGHBORS

MASSES: Tuple[float, ...] = (0.0, 0.1, 0.5, 1.0, 2.0, 5.0)
GOSSET_N = ROOT_COUNT            # 240
GOSSET_K = NEAREST_NEIGHBORS     # 56
LEECH_N = 196_560
LEECH_K = 4_600
RANDOM_SEEDS: Tuple[int, ...] = tuple(range(8))


# --------------------------------------------------------------------------
# Energy functional
# --------------------------------------------------------------------------
def vacuum_energy_density(adj_eigs: Sequence[float], mult: Optional[Sequence[float]],
                          k: float, n_vertices: int, m: float) -> float:
    """(1/2N) sum mult_i sqrt(max(k - a_i, 0) + m^2). Eigenvalues of a
    connected graph's Laplacian are >= 0; tiny negative rounding is clipped."""
    a = np.asarray(adj_eigs, dtype=np.float64)
    lam = np.clip(k - a, 0.0, None)
    w = np.ones_like(a) if mult is None else np.asarray(mult, dtype=np.float64)
    return float(np.sum(w * np.sqrt(lam + m * m)) / (2.0 * n_vertices))


def eps_table(adj_eigs, mult, k, n_vertices, masses=MASSES) -> Dict[str, float]:
    return {repr(m): vacuum_energy_density(adj_eigs, mult, k, n_vertices, m)
            for m in masses}


# --------------------------------------------------------------------------
# Gosset graph
# --------------------------------------------------------------------------
def gosset_adjacency() -> np.ndarray:
    r = np.array(E8_ROOTS, dtype=np.float64)
    ip = r @ r.T
    adj = (np.abs(ip - 1.0) < 1e-9).astype(np.float64)
    return adj


def gosset_spectrum() -> np.ndarray:
    return np.linalg.eigvalsh(gosset_adjacency())


def count_triangles(adj: np.ndarray) -> int:
    """Independent of the spectrum: enumerate edges and common neighbours."""
    n = adj.shape[0]
    nbrs = [set(np.nonzero(adj[i])[0].tolist()) for i in range(n)]
    total = 0
    for i in range(n):
        for j in nbrs[i]:
            if j > i:
                total += len([x for x in nbrs[i] & nbrs[j] if x > j])
    return total


def gosset_witnesses() -> dict:
    adj = gosset_adjacency()
    ev = np.linalg.eigvalsh(adj)
    tri = count_triangles(adj)
    n, k = GOSSET_N, GOSSET_K
    s1, s2, s3 = float(ev.sum()), float((ev ** 2).sum()), float((ev ** 3).sum())
    tol = 1e-8
    return {
        "N": n, "k": k, "triangles": tri,
        "sum_a": s1, "sum_a2": s2, "sum_a3": s3,
        "expect_sum_a": 0.0, "expect_sum_a2": n * k, "expect_sum_a3": 6 * tri,
        "regular": bool(np.all(adj.sum(axis=1) == k)),
        "pass": (abs(s1) < tol and abs(s2 - n * k) < 1e-6 * n * k
                 and abs(s3 - 6 * tri) < 1e-6 * max(6 * tri, 1)
                 and bool(np.all(adj.sum(axis=1) == k))),
    }


def distinct_spectrum(ev: Sequence[float], decimals: int = 6) -> List[Tuple[float, int]]:
    vals = np.round(np.asarray(ev), decimals)
    uniq, counts = np.unique(vals, return_counts=True)
    return [(float(u), int(c)) for u, c in zip(uniq[::-1], counts[::-1])]


# --------------------------------------------------------------------------
# Leech graph from design theory (exact rational arithmetic)
# --------------------------------------------------------------------------
def harmonic_dim(n: int, j: int) -> int:
    """dim of degree-j harmonic polynomials on R^n."""
    if j == 0:
        return 1
    return comb(n + j - 1, j) - (comb(n + j - 3, j - 2) if j >= 2 else 0)


def gegenbauer(j: int, lam: Fraction, x: Fraction) -> Fraction:
    g0, g1 = Fraction(1), 2 * lam * x
    if j == 0:
        return g0
    for i in range(2, j + 1):
        g0, g1 = g1, (2 * x * (i + lam - 1) * g1 - (i + 2 * lam - 2) * g0) / i
    return g1


def leech_spectrum() -> List[Tuple[Fraction, int]]:
    """(eigenvalue, multiplicity) of the inner-product-2 graph on the 196,560
    minimal vectors. Degrees 0..5 from Gegenbauer polynomials; degree 6 from
    trace(A) = 0 (multiplicity = remainder)."""
    n_dim = 24
    lam = Fraction(n_dim - 2, 2)
    t = Fraction(2, 4)  # normalised inner product 2/4
    out: List[Tuple[Fraction, int]] = []
    for j in range(6):
        theta = LEECH_K * gegenbauer(j, lam, t) / gegenbauer(j, lam, Fraction(1))
        out.append((theta, harmonic_dim(n_dim, j)))
    m6 = LEECH_N - sum(m for _, m in out)
    trace = sum(th * m for th, m in out)
    out.append((-trace / m6, m6))
    return out


def leech_witnesses() -> dict:
    spec = leech_spectrum()
    s0 = sum(m for _, m in spec)
    s1 = sum(th * m for th, m in spec)
    s2 = sum(th * th * m for th, m in spec)
    integral = all(th.denominator == 1 for th, _ in spec)
    return {
        "N": LEECH_N, "k": LEECH_K,
        "eigenvalues": [{"value": str(th), "mult": m} for th, m in spec],
        "sum_mult": s0, "sum_a_mult": str(s1), "sum_a2_mult": str(s2),
        "expect_sum_mult": LEECH_N, "expect_sum_a_mult": "0",
        "expect_sum_a2_mult": LEECH_N * LEECH_K,
        "top_eigenvalue_is_k": spec[0][0] == LEECH_K,
        "eigenvalues_integral": integral,
        "pass": (s0 == LEECH_N and s1 == 0 and s2 == LEECH_N * LEECH_K
                 and spec[0][0] == LEECH_K and integral),
    }


# --------------------------------------------------------------------------
# Controls: ring, path, random regular
# --------------------------------------------------------------------------
def ring_adjacency(n: int) -> np.ndarray:
    a = np.zeros((n, n))
    for i in range(n):
        a[i, (i + 1) % n] = a[(i + 1) % n, i] = 1.0
    return a


def path_adjacency(n: int) -> np.ndarray:
    a = np.zeros((n, n))
    for i in range(n - 1):
        a[i, i + 1] = a[i + 1, i] = 1.0
    return a


def ring_eps_closed_form(n: int, m: float) -> float:
    j = np.arange(n)
    lam = 2.0 - 2.0 * np.cos(2.0 * np.pi * j / n)
    return float(np.sum(np.sqrt(np.clip(lam, 0, None) + m * m)) / (2.0 * n))


def path_eps_closed_form(n: int, m: float) -> float:
    """Adjacency eigenvalues 2cos(pi j/(n+1)), j=1..n; Laplacian of the PATH
    (degree 1 at the ends) is 2 - 2cos(pi j/n), j=0..n-1."""
    j = np.arange(n)
    lam = 2.0 - 2.0 * np.cos(np.pi * j / n)
    return float(np.sum(np.sqrt(np.clip(lam, 0, None) + m * m)) / (2.0 * n))


def laplacian_eigs(adj: np.ndarray) -> np.ndarray:
    lap = np.diag(adj.sum(axis=1)) - adj
    return np.linalg.eigvalsh(lap)


def eps_from_laplacian(lap_eigs: np.ndarray, n: int, m: float) -> float:
    return float(np.sum(np.sqrt(np.clip(lap_eigs, 0, None) + m * m)) / (2.0 * n))


def ring_pipeline_check(n: int = GOSSET_N, masses=MASSES) -> dict:
    """C3: pipeline vs closed form for the ring, 1e-12 relative at each m."""
    lap = laplacian_eigs(ring_adjacency(n))
    rows = []
    for m in masses:
        got = eps_from_laplacian(lap, n, m)
        want = ring_eps_closed_form(n, m)
        rel = abs(got - want) / abs(want)
        rows.append({"m": m, "pipeline": got, "closed_form": want, "rel_err": rel,
                     "pass": rel <= 1e-12})
    return {"n": n, "rows": rows, "pass": all(r["pass"] for r in rows)}


def random_regular_adjacency(n: int, k: int, seed: int, swaps_per_edge: int = 20) -> np.ndarray:
    """Simple k-regular graph: circulant start, then seeded double-edge swaps
    (a-b, c-d) -> (a-d, c-b) that keep the graph simple."""
    if (n * k) % 2 or k >= n:
        raise ValueError("no simple k-regular graph for these n, k")
    rng = random.Random(seed)
    adj = np.zeros((n, n), dtype=np.uint8)
    for i in range(n):
        for d in range(1, k // 2 + 1):
            adj[i, (i + d) % n] = adj[(i + d) % n, i] = 1
        if k % 2:
            adj[i, (i + n // 2) % n] = adj[(i + n // 2) % n, i] = 1
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if adj[i, j]]
    for _ in range(swaps_per_edge * len(edges)):
        e1, e2 = rng.randrange(len(edges)), rng.randrange(len(edges))
        if e1 == e2:
            continue
        a, b = edges[e1]
        c, d = edges[e2]
        if rng.random() < 0.5:
            c, d = d, c
        if len({a, b, c, d}) < 4 or adj[a, d] or adj[c, b]:
            continue
        adj[a, b] = adj[b, a] = adj[c, d] = adj[d, c] = 0
        adj[a, d] = adj[d, a] = adj[c, b] = adj[b, c] = 1
        edges[e1] = (min(a, d), max(a, d))
        edges[e2] = (min(c, b), max(c, b))
    assert np.all(adj.sum(axis=1) == k)
    return adj.astype(np.float64)


def is_connected(adj: np.ndarray) -> bool:
    n = adj.shape[0]
    seen = {0}
    stack = [0]
    while stack:
        u = stack.pop()
        for v in np.nonzero(adj[u])[0].tolist():
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return len(seen) == n


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------
def classify_extremality(value: float, controls: Sequence[float], rel_tol: float = 1e-9) -> str:
    lo, hi = min(controls), max(controls)
    scale = max(abs(value), abs(lo), abs(hi), 1e-300)
    if value < lo - rel_tol * scale:
        return "min"
    if value > hi + rel_tol * scale:
        return "max"
    return "interior"


def run(masses: Sequence[float] = MASSES, seeds: Sequence[int] = RANDOM_SEEDS) -> dict:
    gw = gosset_witnesses()
    lw = leech_witnesses()
    c3 = ring_pipeline_check(masses=masses)

    g_ev = gosset_spectrum()
    g_eps = eps_table(g_ev, None, GOSSET_K, GOSSET_N, masses)

    spec = leech_spectrum()
    l_eps = eps_table([float(t) for t, _ in spec], [m for _, m in spec],
                      LEECH_K, LEECH_N, masses)

    ring_lap = laplacian_eigs(ring_adjacency(GOSSET_N))
    ring_eps = {repr(m): eps_from_laplacian(ring_lap, GOSSET_N, m) for m in masses}
    path_lap = laplacian_eigs(path_adjacency(GOSSET_N))
    path_eps = {repr(m): eps_from_laplacian(path_lap, GOSSET_N, m) for m in masses}

    controls = []
    for s in seeds:
        adj = random_regular_adjacency(GOSSET_N, GOSSET_K, s)
        ev = np.linalg.eigvalsh(adj)
        controls.append({"seed": s, "connected": is_connected(adj),
                         "eps": eps_table(ev, None, GOSSET_K, GOSSET_N, masses)})
    table = {}
    for m in masses:
        key = repr(m)
        vals = [c["eps"][key] for c in controls]
        table[key] = {
            "gosset": g_eps[key], "leech": l_eps[key], "ring_C240": ring_eps[key],
            "path_240": path_eps[key],
            "random_mean": float(np.mean(vals)), "random_min": min(vals),
            "random_max": max(vals), "random_std": float(np.std(vals)),
            "gosset_vs_random": classify_extremality(g_eps[key], vals),
        }
    return {
        "spec": "GCAS-001 (draft, Cosmo, 2026-11-24)",
        "C1_gosset_witnesses": gw,
        "C2_leech_witnesses": lw,
        "C3_ring_pipeline": c3,
        "gosset_distinct_spectrum": distinct_spectrum(g_ev),
        "C4_table": table,
        "control_seeds": list(seeds),
        "verdicts": {"C1": "PASS" if gw["pass"] else "FAIL",
                     "C2": "PASS" if lw["pass"] else "FAIL",
                     "C3": "PASS" if c3["pass"] else "FAIL",
                     "C4": "REPORTED"},
    }


def strata_record(seed: int = 20261124):
    from abom_v8.strata import StrataDimension, StrataEvidenceRecord
    return StrataEvidenceRecord(
        protocol="STRATA-0.1",
        claim_id="GCAS-001",
        hypothesis=("Per-vertex spectral vacuum energy of a massive scalar on the Gosset "
                    "and Leech graphs, compared with ring and random regular controls."),
        evidence_level="analogy",
        seed=seed,
        dimensions=(
            StrataDimension("trace_witnesses", "not_tested", "C1/C2 are implemented; the registered run has not been made."),
            StrataDimension("pipeline_exactness", "not_tested", "C3 ring check is implemented, not yet run as a registered result."),
            StrataDimension("randomized_control", "not_tested", "Eight seeded random 56-regular graphs; not run."),
            StrataDimension("formal_verification", "not_tested",
                            "formal/PAN/Specs/GCAS001.lean: integer trace identities written; not compiled locally, CI lean-formal builds it."),
        ),
        limitations=(
            "Finite toy model; no continuum limit and no physical Casimir effect.",
            "Leech spectrum derived from design theory, not from the earlier audit's scheme data.",
            "Random controls use double-edge swaps, not configuration-model rejection.",
            "Any bearing on PAN is Analogy rung.",
        ),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--authorized", action="store_true",
                    help="confirm Lucas has authorized the run")
    ap.add_argument("--out", default="gcas_001_results.json")
    args = ap.parse_args(argv)
    if not args.authorized:
        print("GCAS-001 is a draft; running it is Lucas's separate call. "
              "Re-run with --authorized.", file=sys.stderr)
        return 2
    res = run()
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res["verdicts"], indent=2))
    return 0 if all(v in ("PASS", "REPORTED") for v in res["verdicts"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
