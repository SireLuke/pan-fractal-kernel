namespace PAN.Specs

/-!
# GCAS-001 trace-witness arithmetic

Integer identities behind the spectral witnesses of `graph_casimir.py`.
Gosset graph: 240 vertices, 56-regular, 756 edges inside each vertex
neighbourhood. Leech graph: 196,560 vertices, 4600-regular, spectrum from
design theory (degrees 0 to 6, multiplicities 1, 24, 299, 2576, 17250, 95680,
80730). Not formalized: the spectra themselves, the vacuum-energy sums.
-/

theorem gcas_gosset_sum_a2 : 240 * 56 = 13440 := by decide
theorem gcas_gosset_triangles : 240 * 756 / 3 = 60480 := by decide
theorem gcas_gosset_sum_a3 : 6 * 60480 = 362880 := by decide

theorem gcas_leech_mult_sum :
    1 + 24 + 299 + 2576 + 17250 + 95680 + 80730 = 196560 := by decide

theorem gcas_leech_sum_a2 : 196560 * 4600 = 904176000 := by decide

/-- Sum of a * mult over the Leech spectrum is zero (trace of adjacency). -/
theorem gcas_leech_trace_zero :
    (4600 : Int) * 1 + 2300 * 24 + 1000 * 299 + 350 * 2576 + 76 * 17250
      + (-10) * 95680 + (-20) * 80730 = 0 := by decide

/-- Sum of a^2 * mult over the Leech spectrum equals N * k. -/
theorem gcas_leech_sum_a2_spectrum :
    (4600 : Int) * 4600 * 1 + 2300 * 2300 * 24 + 1000 * 1000 * 299
      + 350 * 350 * 2576 + 76 * 76 * 17250 + (-10) * (-10) * 95680
      + (-20) * (-20) * 80730 = 904176000 := by decide

end PAN.Specs
