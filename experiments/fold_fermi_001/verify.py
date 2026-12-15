"""FOLD-FERMI-001 Phase A: exact scalar census plus pinned helper parity."""
import importlib.util
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import fermi_yinyang as fy

spec = importlib.util.spec_from_file_location("fold_fermi_helper", ROOT / "abom_v8/occupancy/fermi.py")
assert spec is not None and spec.loader is not None
vf = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = vf
spec.loader.exec_module(vf)

Q = 1000
TOL = 1e-12


def decode(o, b):
    r = math.isqrt(Q * Q - 4 * o)
    assert r * r == Q * Q - 4 * o
    numerator = Q + (r if b else -r)
    assert numerator % 2 == 0
    return numerator // 2


def run():
    fibers = defaultdict(list)
    eye_fibers = defaultdict(list)
    for k in range(Q + 1):
        o = k * (Q - k)
        fibers[o].append(k)
        eye_fibers[k*k + (Q-k)**2].append(k)
    sizes = Counter(map(len, fibers.values()))
    assert sizes == {1: 1, 2: 500}
    assert {tuple(v) for v in fibers.values()} == {tuple(v) for v in eye_fibers.values()}
    for v in fibers.values():
        assert v == sorted({v[0], Q-v[0]})
    counts = Counter()
    def close(a, b):
        assert math.isfinite(a) and abs(a-b) <= TOL, (a, b)
        counts['float_checks'] += 1
    for k in range(Q + 1):
        o = k * (Q-k)
        b = int(k > Q//2)
        assert decode(o, b) == k
        counts['exact_roundtrips'] += 1
        assert decode(o, 1-b) == Q-k
        if k != Q//2:
            assert decode(o, 0) != decode(o, 1)
            counts['wrong_bit_complements'] += 1
        assert k*k - (Q-k)**2 == Q*(2*k-Q)
        assert k*k + (Q-k)**2 == Q*Q-2*o
        assert (2*k-Q)**2 == Q*Q-4*o
        counts['exact_eye_identities'] += 3
        for j in (k, Q-k):
            n = j / Q
            a, c = fy.lobe_area_fractions(n)
            close(a, n); close(c, 1-n)
            a, c = vf.yin_yang_area_fractions(n)
            close(a, n); close(c, 1-n)
            a, c = fy.eye_radius_parameter(n)
            close(a, (1-n)/2); close(c, n/2)
            a, c = vf.focal_radii(n)
            close(a, n/math.sqrt(2)); close(c, (1-n)/math.sqrt(2))
            a, c = vf.lemniscate_area_values(n)
            close(a, n*n); close(c, (1-n)**2)
            close(a-c, 2*n-1)
            close(vf.binary_entropy_bits(n), vf.binary_entropy_bits(1-n))
    for j in range(-100, 101):
        x = j/10
        p = vf.occupancy_profile(x, 0, 1)
        close(p.occupied, 1/(math.exp(x)+1))
        close(p.occupied+fy.occupancy(-x, 0, 1), 1)
        close(p.asymmetry, -math.tanh(x/2))
        close(p.unoccupied, 1-p.occupied)
    for x, expected in [(-1, 1), (0, .5), (1, 0)]:
        assert fy.occupancy(x, 0, 0) == expected
        counts['zero_temperature_checks'] += 1
    for fn, args in [(fy.occupancy, (0,0,-1)), (fy.occupancy, (math.nan,0,1)), (fy.delta, (-.1,)), (fy.delta, (1.1,)), (vf.binary_entropy_bits, (math.nan,)), (vf.binary_entropy_bits, (1.1,)), (vf.focal_radii, (-.1,)), (vf.lemniscate_area_values, (1.1,))]:
        try:
            fn(*args)
        except ValueError:
            counts['invalid_controls'] += 1
        else:
            raise AssertionError((fn.__name__, args))
    assert counts['exact_roundtrips'] == 1001
    assert counts['wrong_bit_complements'] == 1000
    return dict(sorted(dict(counts, states=Q+1, fibers=len(fibers), paired_fibers=sizes[2], singleton_fibers=sizes[1], phi_only_max_success=501, phi_only_total=1001, status='PASS').items()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    print(json.dumps(run(), indent=2, sort_keys=True))
