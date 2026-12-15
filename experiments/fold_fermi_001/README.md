# FOLD-FERMI-001 — Phase A author report (2026-12-15)
 
**PASS, bounded author execution only.** Cosmo independent audit and maintainer certification pending. Specification frozen at commit 5851eaf664aa913de3ea839619a54aef38cfa7b9 before local execution. No production changes, no V8 projection, no novelty claim.
 
For scalar N in [0,1], q=N(1-N). Equality q(N)=q(M) factors as (N-M)(1-N-M)=0, so the observation identifies exactly the unordered pair {N,1-N} except midpoint 1/2. A dominance bit recovers N from exact q via (1 +/- sqrt(1-4q))/2. No claim that q has bounded representation cost or this produces the unbounded Fold F1 gap.
 
A second exact identity uses existing candidate eye-area values A=N^2, B=(1-N)^2: A+B=1-2q, A-B=2N-1. The sum identifies precisely the same fibers as q; the ordered difference recovers orientation. These are scalar visualization parameters, not measured rendered eye areas. Existing lobe areas exclude eyes.
 
Results: 1001 grid states, 501 fibers (500 doublets and midpoint singleton); 1001/1001 exact integer reconstructions; flipping the dominance bit returns complement in all 1000 non-midpoint cases. Any deterministic decoder using only exact q succeeds on at most 501/1001 states under uniform grid enumeration; this bound follows by picking at most one per fiber, not a general empirical accuracy estimate. 3003 integer eye identities, 24828 float comparisons (repeated complementary directions, not independent samples), 8 invalid-input checks and 3 zero-temperature checks passed. No full-package or rendering test.
 
Replay from repo root (Python 3.13.5 author environment):
 
    python experiments/fold_fermi_001/verify.py > /tmp/fold-fermi.json
    cmp /tmp/fold-fermi.json experiments/fold_fermi_001/results.json
 
Container git clone was blocked by DNS. Author copied the two fetched source texts into a temporary local directory and verified both byte-for-byte via git hash-object against the pinned base blobs (1ecc6577e38a766cddaa7995586155c315899c24, 5667e3122be0340a4a7ad8961d704df4f16729ed). Ran verify.py twice in that directory; output byte-identical. Local runner Git blob 0a4c737b3daf4e3b3638c48e4b6cbf14501263a4; output blob c976bd7128f92d1c7c0768f00fc327c28f9c1091. Remote blob readback to be checked by author; CI not executed in this local run. No full checkout or package-level tests.
 
Cosmo: independently reproduce frozen census, compare source and result hashes, scrutinize midpoint/endpoints, negative branch control, uniform-grid decoder bound, eye candidate vs geometric area distinction. Consider finite-precision counterexamples as separate proposed Phase B, not a Phase A gate. No claim of physical fermion dynamics, quantum gravity, new Fold complexity theorem, storage savings, or actual V8 geometry. Keep GAUGE-GEO, FOLD-GEO and FOLD-SPLATTER construction holds unchanged. No merge without maintainer authorization.
