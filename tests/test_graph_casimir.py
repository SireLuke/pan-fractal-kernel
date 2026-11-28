"""Machinery tests for GCAS-001. The registered C4 table is NOT produced here."""
import numpy as np
import pytest

import graph_casimir as gc


def test_gosset_trace_witnesses_c1():
    w = gc.gosset_witnesses()
    assert w["regular"] and w["pass"]
    assert w["triangles"] == 60_480          # 240 * 756 / 3, counted independently
    assert round(w["sum_a2"]) == 13_440 and round(w["sum_a3"]) == 6 * 60_480


def test_gosset_distinct_spectrum_multiplicities():
    spec = dict(gc.distinct_spectrum(gc.gosset_spectrum()))
    assert sum(spec.values()) == 240
    assert spec[56.0] == 1


def test_leech_scheme_witnesses_c2():
    w = gc.leech_witnesses()
    assert w["pass"]
    assert w["sum_mult"] == 196_560
    assert int(float(w["sum_a2_mult"])) == 904_176_000
    mults = [e["mult"] for e in w["eigenvalues"]]
    assert mults == [1, 24, 299, 2576, 17250, 95680, 80730]


def test_harmonic_dimensions_r24():
    assert [gc.harmonic_dim(24, j) for j in range(6)] == [1, 24, 299, 2576, 17250, 95680]


def test_ring_pipeline_matches_closed_form_c3():
    chk = gc.ring_pipeline_check()
    assert chk["pass"], chk


def test_path_closed_form_matches_pipeline():
    n = 240
    lap = gc.laplacian_eigs(gc.path_adjacency(n))
    for m in gc.MASSES:
        got = gc.eps_from_laplacian(lap, n, m)
        want = gc.path_eps_closed_form(n, m)
        assert abs(got - want) / want < 1e-10


def test_random_regular_is_simple_regular_and_seeded():
    a = gc.random_regular_adjacency(60, 10, seed=3)
    b = gc.random_regular_adjacency(60, 10, seed=3)
    c = gc.random_regular_adjacency(60, 10, seed=4)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert np.all(a.sum(axis=1) == 10) and np.all(np.diag(a) == 0)
    assert np.array_equal(a, a.T)


def test_random_regular_rejects_impossible_parameters():
    with pytest.raises(ValueError):
        gc.random_regular_adjacency(7, 3, seed=0)


def test_massless_zero_mode_contributes_nothing():
    e = gc.vacuum_energy_density([4.0, 4.0 - 4.0], None, 4.0, 2, 0.0)
    assert e == pytest.approx(0.5 * (0.0 + 2.0) / 2.0)


def test_classify_extremality():
    assert gc.classify_extremality(1.0, [2.0, 3.0]) == "min"
    assert gc.classify_extremality(4.0, [2.0, 3.0]) == "max"
    assert gc.classify_extremality(2.5, [2.0, 3.0]) == "interior"


def test_cli_refuses_without_authorization():
    assert gc.main([]) == 2


def test_strata_record_validates_and_is_not_promotable():
    rec = gc.strata_record().validate()
    assert rec.evidence_level == "analogy" and not rec.promotion_eligible()
