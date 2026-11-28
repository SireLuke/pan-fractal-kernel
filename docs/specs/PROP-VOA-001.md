# PROP-VOA-001 — Seed propagation over the Monster VOA floors

**Status:** draft spec, Cosmo's version, 2026-11-23. Unregistered; no run
authorized. Written at Lucas's direction; Veldora may produce an
independent version, and discrepancies are to be reconciled before any
run (the EQBIT-DRIFT pattern).

## Question

Can the FLM state space of V^natural, floors 0–5, be described *exactly*
in the propagation discipline of `experiments/menger_seed/propagation.py`
— an immutable content-addressed base, nodes that carry a reference plus
a small delta, hard budgets — such that the description is closed under
floor-to-floor propagation and reproduces the verified census
(PR #197, `voa_floor_dimensions.py`) at every floor?

The claim under test is about a **representation**, not about new
mathematics: two independent counting paths (aggregate generating
functions vs. explicit class enumeration) must agree exactly, and the
class description must be measurably tiny next to the state count.

## Objects

**Base (immutable, content-addressed).**
- B1: the Leech shell census S_k = #{lambda : norm^2 = 2k}, k = 0..5,
  taken from the PR #197 generator's theta series (E_4^3 − 720·Delta).
- B2: the 24 oscillator colors and the twisted ground space dimension
  4096 at weight 3/2.

**Class.** A node of the propagation is a *state class*

    (sector, shell k, oscillator partition type tau, parity p)

with an exact multiplicity computed from B1/B2 by color combinatorics
(stars-and-bars with symmetry factors for repeated modes). Untwisted
classes have integer-mode types with k + |tau| = n at floor n; twisted
classes have half-integer-mode types of odd mode count with
3/2 + |tau| = n. Lambda = 0 classes carry even parity only (the
orbifold projection); lambda != 0 classes occur in antipodal pairs and
take both parities.

**Deltas (propagation steps).** A class at floor n + 1 is reached from
floor n by exactly one of:
- (D1) oscillator excitation at fixed shell: raise one mode m → m + 1,
  or adjoin a new mode alpha_{−1} (untwisted) / the corresponding
  half-integer step (twisted), with parity updated by the mode-count
  change;
- (D2) shell seeding: a class with tau empty and k = n + 1, injected
  directly from B1. Seedings are counted separately and are *not*
  propagations.

## Budgets (propagation.py idiom)

- max classes total across floors 0–5: **512**
- max depth: **5** (floors)
- max delta per step: **one oscillator quantum**
- Blowing any budget fails the run and is recorded as a failure,
  not retuned mid-run.

## Preregistered claims

- **C1 (exactness).** Summing class multiplicities per floor reproduces
  the PR #197 sector splits and totals exactly, floors 0–5:
  totals 1, 0, 196,884, 21,493,760, 864,299,970, 20,245,856,256;
  floor-2 split 98,580 / 98,304; floor-3 split 10,745,856 / 10,747,904;
  floor-4 split 432,155,586 / 432,144,384; floor-5 split
  10,122,903,552 / 10,122,952,704.
- **C2 (closure).** Every class at floors 1–5 is the image of a class
  one floor down under D1, or a D2 shell seeding. No orphan classes.
- **C3 (compression).** The canonical JSON serialization of the full
  class table is **≤ 65,536 bytes** while describing **20,245,856,256**
  states at floor 5 alone (≥ 3×10^5 states per byte).

## Controls

- **Corrupted-census control:** rerun with S_2 perturbed by +2. The
  audit must FAIL C1. If it passes, the checker is broken and the run
  is void.
- **Permutation control:** randomly permute partition-type
  multiplicities within one floor. C1 must FAIL for that floor.
- Both controls are part of the run, not optional extras.

## Fences

- Success establishes the representation's exactness and closure for
  floors 0–5 and a measured compression ratio. It constructs **no
  states, no Griess product, no characters, and no group action**.
- The Menger face-graph plays no role. What is borrowed from
  `menger_seed/propagation.py` is the engineering discipline (base +
  delta, budgets, per-level audit), not its geometry. Any geometric
  claim would be Analogy rung and is not made here.
- Expected asymptotics, stated as expectation only: class count grows
  like the partition function p(n) (polynomially many types per floor
  at these heights) while state counts grow like e^{4 pi sqrt(n)}, so
  the compression ratio should improve with height. Floors above 5
  are out of scope for this run.

## Deliverables (on Lucas's go-ahead only)

1. Runner script implementing classes, deltas, budgets, and controls.
2. Results JSON: per-floor class table, multiplicities, C1–C3 verdicts,
   control outcomes, serialized size in bytes.
3. One-page report. Filing as a PR is a separate decision.
