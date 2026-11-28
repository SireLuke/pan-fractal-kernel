namespace PAN.Specs

/-!
# PROP-VOA-001 arithmetic receipts

Closed natural-number identities tying the class multiplicities of
`prop_voa.py` to the census literals for floors 2 and 3, and the stated floor
4 and 5 splits to their totals. Not formalized here: the VOA itself, the
orbifold projection, the partition enumeration, closure (C2), and C1 for
floors 4 and 5 from the class table. Those stay computational.
-/

/-- Leech shell sizes `S_2`, `S_3` (theta series coefficients). -/
def leechS2 : Nat := 196560
def leechS3 : Nat := 16773120

theorem prop_voa_pairs_S2 : leechS2 / 2 = 98280 := by decide
theorem prop_voa_pairs_S3 : leechS3 / 2 = 8386560 := by decide

/-- Floor 2 untwisted: lambda = 0 with two oscillators (C(25,2)) plus S_2/2. -/
theorem prop_voa_floor2_untwisted : 25 * 24 / 2 + leechS2 / 2 = 98580 := by decide

/-- Floor 2 twisted: 24 colors times the 4096-dimensional ground space. -/
theorem prop_voa_floor2_twisted : 24 * 4096 = 98304 := by decide

theorem prop_voa_floor2_total :
    (25 * 24 / 2 + leechS2 / 2) + 24 * 4096 = 196884 := by decide

/-- Floor 3 untwisted: lambda = 0 {2,1}, shell 2 with one oscillator, shell 3. -/
theorem prop_voa_floor3_untwisted :
    24 * 24 + (leechS2 / 2) * 24 + leechS3 / 2 = 10745856 := by decide

/-- Floor 3 twisted: {3/2} and {1/2,1/2,1/2} (C(26,3) = 2600) times 4096. -/
theorem prop_voa_floor3_twisted :
    (24 + 26 * 25 * 24 / 6) * 4096 = 10747904 := by decide

theorem prop_voa_floor3_total :
    (24 * 24 + (leechS2 / 2) * 24 + leechS3 / 2) + (24 + 26 * 25 * 24 / 6) * 4096
      = 21493760 := by decide

theorem prop_voa_floor4_split : 432155586 + 432144384 = 864299970 := by decide
theorem prop_voa_floor5_split : 10122903552 + 10122952704 = 20245856256 := by decide

/-- The 3e5 states-per-byte threshold is implied by the 65,536-byte cap. -/
theorem prop_voa_c3_threshold_implied : 300000 * 65536 ≤ 20245856256 := by decide

end PAN.Specs
