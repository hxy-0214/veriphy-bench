-- The guarded UInt32 subtraction models saturating_sub. Nat subtraction
-- truncates at zero, as in max(usage - 100, 0) on the Python side.
theorem quota_overage_u32_equiv (u : UInt32) :
    (if u > 100 then (u - 100).toNat else 0) = u.toNat - 100 := by
  split <;> rename_i h
  · exact UInt32.toNat_sub_of_le u 100 (UInt32.le_of_lt h)
  · rw [GT.gt, UInt32.lt_iff_toNat_lt] at h
    exact (Nat.sub_eq_zero_of_le (Nat.le_of_not_gt h)).symm

#print axioms quota_overage_u32_equiv
