# Reading the verification receipt

Run from this directory with Python 3.9 or later. The runner uses the standard library and writes generated files to temporary directories.

```sh
python scripts/run_oracles.py
```

Exit code 0 means the reference passed the checks available on this machine and each negative control failed for the expected reasons. A changed frozen source, unexpected verdict or compiler failure produces `NEEDS_FIX` and exit code 1. Check the following JSON fields to see what ran.

| Field | Value | Evidence |
| --- | --- | --- |
| `lean_migrate.kernel.status` | `verified` | Lean 4.36.0 checked the proof. The fully elaborated declaration type matched its frozen hash and the reported axioms were allowed. |
| | `skipped` | The pinned kernel was unavailable. Only the source and manifest checks ran for the proof. |
| `lean_migrate.rust` | `compiled` | The runner built the Rust program with `rustc`, compared five results with Python and checked rejection of −1 and 2³². |
| | `source_model` | The runner extracted the threshold from the frozen Rust expression and evaluated its saturating subtraction in Python. No binary ran. |

The theorem relates two mathematical models on every `UInt32` input. The executable comparisons cover the listed inputs. The wider harness's regression suite is separate. The proof and program hashes use UTF-8 with LF line endings. The elaborated type hash uses the whitespace-normalized result of Lean's `#check @quota_overage_u32_equiv` with `pp.all` enabled.

## Inspect the CAD fixture

To keep a copy of the files for inspection, run this from a Python shell at the repository root.

```python
from tracks.cad_fluidic_dfm.audit_demo import generate, audit

generate("example")
print(audit("example"))
```

The bundled reader covers the ASCII R12 entities used in this fixture. You can also open `example/sheet.dxf` in an independent CAD reader. Model units are millimetres. Envelopes include view geometry and exclude leaders and notes. The drawing uses the DXF diameter escape `%%c`.

The four synthetic mass flows in `example/manifold.json` are the inlet, two load branches and the return, in kg/s. The absolute difference between the inlet and the sum of the three outgoing flows must be below 10⁻⁶ kg/s. All flows must vanish at shutoff. The relief crest must be at least 185 mm above the shutoff liquid level. The dry bus must be above both liquid levels. These are fixture checks only. Physical isolation, flow transients and hardware safety require separate validation.
