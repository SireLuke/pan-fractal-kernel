"""Machinery tests for DHN-LAT-001 on small boxes. The preregistered grid and
the pass/fail verdicts for C1-C5 are NOT evaluated here."""
import numpy as np
import pytest

import dhn_lattice_kink as dk


def test_site_count_and_centering():
    assert dk.n_sites(40.0, 0.25) == 160
    x = dk.sites(10, 1.0)
    assert x[0] == -x[-1]
    with pytest.raises(ValueError):
        dk.n_sites(40.0, 0.3)


def test_newton_converges_to_stationary_profile():
    out = dk.minimize_profile(40, 0.5, -1.0, 1.0)
    assert out["residual"] < 1e-10


def test_vacuum_profile_is_flat():
    out = dk.minimize_profile(40, 0.5, 1.0, 1.0)
    assert np.allclose(out["phi"], 1.0)
    assert out["energy"] == pytest.approx(0.0, abs=1e-14)


def test_vacuum_spectrum_is_above_meson_mass():
    ev = dk.fluctuation_eigs(np.ones(40), 0.5)
    assert ev.min() > 1.0 - 1e-6


def test_kink_has_one_near_zero_mode_on_small_box():
    out = dk.minimize_profile(80, 0.25, -1.0, 1.0)
    ev = dk.fluctuation_eigs(out["phi"], 0.25)
    assert (ev < 0.05).sum() == 1


def test_antikink_matches_kink_exactly_in_spectrum():
    k = dk.run_point(20.0, 0.5)
    ak = dk.run_point(20.0, 0.5, left=1.0, right=-1.0)
    assert abs(k["delta_M_lat"] - ak["delta_M_lat"]) < 1e-9


def test_matched_counting_same_size_spectra():
    p = dk.run_point(20.0, 0.5)
    assert p["N"] == 40 and len(p["kink_omega2_lowest5"]) == 5


def test_zero_point_sum_clips_tiny_negative_eigenvalues():
    assert dk.zero_point_sum(np.array([-1e-14, 4.0])) == pytest.approx(1.0)


def test_cli_refuses_without_authorization():
    assert dk.main([]) == 2


def test_strata_record_validates_and_is_not_promotable():
    rec = dk.strata_record().validate()
    assert not rec.promotion_eligible()
