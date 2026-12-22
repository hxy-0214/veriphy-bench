# veriphy-bench — Deterministic CAD/Fluidic & Lean 4 Migration Verification Slice

[![Oracle: Lean 4.36.0](https://img.shields.io/badge/Lean_4-4.36.0_Kernel_Gate-2DD4BF?style=flat-square)](#1-lean-4-systems-migration-oracle)
[![Oracle: ezdxf + Fluidic DFM](https://img.shields.io/badge/Physical_CAD-ezdxf_%2B_Hydraulic_DFM-38BDF8?style=flat-square)](#2-parametric-dxf--fluidic-dfm-oracle)

**`veriphy-bench`** provides self-contained, runnable deterministic grading slices maintained by **DS Systems Research** ([dslifeos.com](https://dslifeos.com)). Each task pairs a multi-constraint engineering specification with a fast (`<30s`) automated verifier running inside an isolated environment to expose silent structural drift in multi-step coding and physical engineering workflows.

---

## Why Deterministic Domain Oracles?

Across multi-hour debugging and iterative design revisions, frontier reasoning models frequently pass local spot checks while introducing **silent structural drift**:

- **In 2D/3D Mechanical & Fluidic CAD**: Modifying a local slot depth or bore dimension silently causes multi-view bounding-box collisions (`24 × 93 mm` envelope overlap), mirrors asymmetric datum chamfers, drops hole/shaft fit classes (e.g., `Ø22 H7` unilateral hole lower deviation `0`) or bilateral `±` limits, or violates relief-head and anti-siphon margins at pump shutoff in closed-loop hydraulic/coolant manifolds.
- **In Cross-Language Systems Migration (`Python -> Rust`)**: Porting stateful quota, locking, or numerical routines introduces fixed-width unsigned underflow/overflow mismatches (`UInt32` vs unbounded `int`) or weakens `∀`-quantified theorem preconditions to pointwise/existential forms (`declaration drift`).

---

## Benchmark Tracks

### 1. Lean 4 Systems Migration Oracle

Located in `tracks/lean_migrate/`. Models both a reference Python specification and its native Rust port (`saturating_sub` over `UInt32` quota boundaries) in **Lean 4 (`v4.36.0`)** and couples formal proof checking with differential boundary-value probes against the actual executables:

- **Zero `sorryAx`**: Any incomplete proof term or unauthorized axiom outside `["propext", "Quot.sound"]` triggers immediate `NEEDS_FIX`.
- **Anti-Drift Signature Pinning**: Target theorem declarations and AST types are locked prior to synthesis so an agent cannot pass by weakening `∀`-quantified preconditions.
- **Differential Boundary-Value Probes**: Automated checks across `{0, 99, 100, 101, u32::MAX}` and negative out-of-domain rejections bind the formal Lean model to the runnable Python and Rust code.

### 2. Parametric DXF & Fluidic DFM Oracle

Located in `tracks/cad_fluidic_dfm/`. Evaluates iterative mechanical drafting and modular hydraulic manifold routing via independent geometric and physical read-back:

- **Independent DXF Geometry & Tolerance Audit**: Parses generated mechanical sheet entities from disk (rather than trusting generator internal variables) to verify full-sheet entity counts (`101` entities on our 6-tooth internal spline and 4-segment sectioned bore benchmark), non-overlapping multi-view envelopes (`80 × 100 mm` and `40 × 100 mm`), directed chamfer orientation, and explicit fit/GD&T strings (`Ø22 H7`).
- **Coupled Hydraulic Conservation & Shutoff Interlock Check**: Verifies branch mass-balance residuals (`< 1e-6`), relief-head margins (`Δh ≥ 185 mm`), and dry-side electrical isolation at peak flow and pump shutoff.

---

## Quick Verification Run

```bash
python scripts/run_oracles.py
```

```text
veriphy-bench/
├── README.md
├── tracks/
│   ├── lean_migrate/          # Reference Python, Rust port, Lean 4.36 proof & manifest
│   └── cad_fluidic_dfm/       # Parametric DXF geometry/tolerance & hydraulic shutoff auditor
└── scripts/
    └── run_oracles.py         # Self-contained pass & synthetic-drift verification runner
```

## Contact & Citation

Maintained by **DS Systems Research** ([https://dslifeos.com](https://dslifeos.com) · `research@dslifeos.com`). For frontier model benchmark evaluation or failure-telemetry schemas, reach out via email or GitHub ([@hxy-0214](https://github.com/hxy-0214)).
