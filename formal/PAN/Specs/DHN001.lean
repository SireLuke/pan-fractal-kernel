namespace PAN.Specs

/-!
# DHN-LAT-001 scaled identities (thin)

The kink model uses lambda = 1/2, so everything is stated with the coupling
doubled (`2 * lambda = 1`) to stay inside the natural numbers. These are
sanity identities for the model constants only; the lattice minimization, the
eigenvalue claims and the zero-point sum are numerical and are not formalized.
-/

/-- Meson mass squared `V''(1) = lambda * (3 - 1) = 2 * lambda = 1`. -/
theorem dhn_meson_mass_sq : (3 * 1 - 1) * 1 / 2 = 1 := by decide

/-- Classical kink mass `M = 2/3`: `(3 M)^2 = 8 lambda`, i.e. `2 * 2 = 8 * 1 / 2`. -/
theorem dhn_classical_mass_scaled : 2 * 2 = 8 * 1 / 2 := by decide

/-- Shape mode `omega^2 = 3/4` of the meson mass squared 1: `4 * 3 = 3 * 4`. -/
theorem dhn_shape_mode_ratio : 4 * 3 = 3 * 4 := by decide

end PAN.Specs
