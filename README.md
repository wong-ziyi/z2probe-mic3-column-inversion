<div align="center">

# Resolving the Accuracy–Calibration Trap in Nonlinear 3D Microscope Column Inversion

**Training-free smooth 3D relativistic ray tracing, open-loop Schur-complement Fisher experimental design, and split-calibrated uncertainty for Level 1 (18 parameters) and Level 2 (33 parameters) in under 1.7% of the imaging budget**

Machine Learning for Microscopy Hackathon 3 (MLM3) · Challenge 2.4 · **Team Z² Probe**  
Kun Zhao *(Team Leader; Department of Oral Rehabilitation and Regenerative Medicine)* & Ziyi Wang *(Department of Advanced International and Information Dentistry)*  
Graduate School of Medicine, Dentistry and Pharmaceutical Sciences, Okayama University, Japan

[![License: MIT (own code)](https://img.shields.io/badge/license-MIT%20(own%20code)-2da44e)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12%20(tested)%20%7C%20%3E%3D3.10-3776ab)](pyproject.toml)
[![Detailed Online Dashboard](https://img.shields.io/badge/dashboard-live-8250df)](https://www.wong-ziyi.com/z2probe-mic3-column-inversion/)
[![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-0969da)](https://github.com/wong-ziyi/z2probe-mic3-column-inversion/releases/tag/v1.0.0)

[**2-Page Report PDF**](https://github.com/wong-ziyi/z2probe-mic3-column-inversion/releases/tag/v1.0.0) · [**Detailed Online Dashboard**](https://www.wong-ziyi.com/z2probe-mic3-column-inversion/) *(local: [`docs/dashboard/index.html`](docs/dashboard/index.html))* · [**2-Minute Video Presentation**](https://github.com/wong-ziyi/z2probe-mic3-column-inversion/releases/tag/v1.0.0) · [Quick Start](#quick-start-reproduce-expected-outputs) · [Results](#results-on-40-unseen-columns) · [Dependencies & Model Weights](#environment-dependencies-and-model-weights)

</div>

---

## Discovery Summary and Challenge Outputs

Calibrating an electromagnetic microscope column whose as-built lenses depart from optical blueprints by millimeters exposes an unexpected **accuracy–calibration trap**. Without neural training data or pretrained weights, pairing a smooth 19-ray 3D relativistic ray-tracing model with open-loop Schur-complement Fisher ordering (**H2**) and split-calibrated uncertainty scaling resolves three coupled physical challenges across **40 unseen columns** on the simulated 300 keV digital twin:

1. **Optical caustics defeat linear and paraxial shortcuts, whereas smooth 3D ray tracing scales to 33 parameters.** One linearized step triples axial error (`1.447 → 4.391 mm`, score `0.220`), and first-order paraxial replica bounds match only `8/18` Level 1 (`8/6/4`; camera-only `0/7/11`), `17/33` Level 2, and `34/52` Level 3 reference labels. Smooth C¹ Hermite-tapered 3D RK4 propagation (`13.46 nm` blueprint agreement across 512 launch rays per setting; 19-ray inversion stencil) lifts unseen Level 2 full columns from **0.433** to **0.877** in **1.65%** of the budget.
2. **The Accuracy–Calibration Trap (`H1` vs. `H2`).** On 20 unseen Level 1 columns (`1.32%` budget), closed-loop active probing (**H1**) leads raw geometry (`0.325 mm` axial error, **43.1%** below fixed sweeps; `0.936` accuracy, `0.919` raw score). However, one non-convergent calibration outlier (Column 29, chi-squared per valid residual `1983.3`; cause unresolved) inflates its uncertainty scale **6.4×** above leave-one-out (`3.711 → 23.836`, **7.2×** static Fisher's `3.319`), dropping its calibrated score to **0.831** and refuting the claim that adaptive probing always wins under joint scoring. Open-loop static Fisher (**H2**) avoids that tail jump, leading calibrated scoring on Level 1 (**0.895**, axial error `0.447 mm`, **21.7%** below fixed sweeps `0.571 mm`, `3.8×` below blueprint; paired difference 95% CI `−0.116 to +0.353 mm`, `10/20` axial wins) and Level 2 (**0.877**), with all **40/40** columns above **0.50**.
3. **Realized identifiability gap and exposure sensitivity.** Idealized 3D Cramér–Rao bounds predict `18/0/0` (Level 1) and `33/0/0` (Level 2; reference `31/2/0`) well-identified parameters, whereas nonlinear blind inversion yields **12.1/4.6/1.3** (`67%` well) and **18.1/6.7/8.2** (`55%` well) after split calibration. In an exploratory fourfold exposure reduction (`0.0025 s` on 10 Level 1 design columns), mean scores shifted under `0.001`, suggesting optimization convergence error outweighs electron shot noise in this `8×8`-binned regime.

<p align="center">
  <img src="assets/gif1_column_ray_caustics.gif" alt="300 keV 19-ray 3D trajectories crossing optical caustics and converging to calibrated parameter intervals" width="88%">
</p>

### Challenge 2.4 Expected Outputs (`solve.py`)

Challenge 2.4 requests blind recovery of hidden as-built parameters for a simulated **Titan 300 keV TEM** using only free-lens-control calls (`set_lens`, `set_deflector`, `set_specimen`, `set_ht_offset`, `reset`, `acquire`). For each level and seed, `solve.py` writes one submission JSON containing:

1. **`estimates`:** every hidden parameter as `[value, 1-sigma]` (positions in mm, Glaser half-widths in mm, gains, deflector coil rotations in degrees),
2. **`identifiability`:** per-parameter tier (`well` if ratio r < 0.10, `coarse` if 0.10 ≤ r < 0.50, `not` if r ≥ 0.50, where r is calibrated uncertainty divided by prior standard deviation),
3. **`acquisitions`:** weighted full acquisitions under `max(1, floor(t_exp / 5.0)) / sqrt(binning)` (budget `3,000.0`, lower cost breaks ties).

Scores weight parameter accuracy by 60% and ±2σ interval quality by 40% (`0.6 : 0.4`). We reconstruct **18 parameters at Level 1** and **33 parameters at Level 2**; at **Level 3** (52 parameters, condenser aperture and hysteresis), `solve.py` returns the blueprint baseline and prior uncertainties.

```json
{
  "team": "mic3_team", "level": "L2", "seed": 110, "images": 140, "acquisitions": 49.497, "seconds": 230.3,
  "estimates": {"diffraction_lens": {"z_mm": [1062.55, 1.45], "half_width_mm": [4.980, 0.012], "gain": [1.0321, 0.0022]}},
  "identifiability": {"diffraction_lens.z_mm": "not", "diffraction_lens.half_width_mm": "well", "diffraction_lens.gain": "well"}
}
```
*(Abbreviated schema excerpt from our local HTTP `solve.py --level L2 --seed 110` verification run; pass `--team "Z2 Probe"` when submitting. Full receipt [0.892, accuracy 0.940, tiers 18/4/11, zero label mismatches under `tem_twin3.column_oracle.score.score`] is archived in `bench/results/2026-12-16-column-2-4-solve-http-smoke-l1-l2/http_smoke_receipt.json`.)*

---

## Quick Start: Reproduce Expected Outputs

### 1. Fast Offline Replay, Verification & Unified Dashboard (CPU only, `< 20 s` after install)

```bash
git clone https://github.com/wong-ziyi/z2probe-mic3-column-inversion.git
cd z2probe-mic3-column-inversion
python -m venv .venv && source .venv/bin/activate
make install        # pip install -e ".[test]" (CPU only; 0 model weights to download)
make replay         # solve.py --help + rebuild unified offline dashboard into runs/replay/dashboard.html (< 5 s)
make verify-stats   # verify all 26 headline numbers + lockfile parity + fail-closed mutation checks (< 1 s)
make test           # full offline pytest suite (215 offline tests pass, 4 optional tests skipped, 0 failed)
```

`make dashboard` rebuilds the unified, tabbed standalone HTML dashboard into `runs/replay/dashboard.html` so local replays keep `git status` clean. Single-level diagnostics also remain available via `python scripts/build_column_2_4_dashboard.py --results <results.json> --out <dest.html>`.

### 2. Run `solve.py` Against a Local Column Server (Optional External Simulator Environment)

Start a separate instance of the pinned upstream column server in its external simulator environment (EDMORE + `MLM3_Challenges`) for each level and seed, then invoke `solve.py`:

```bash
# Level 1 (seed 11: reproduces score 0.905 in ~201 s)
python -B -m tem_twin3.column_oracle.server --level L1 --seed 11 --host 127.0.0.1 --port 8790 --budget 3000
python solve.py --level L1 --seed 11 --url http://127.0.0.1:8790 --out runs/L1_11.json --team "Z2 Probe"

# Level 2 (seed 110: separate server instance on port 8791; reproduces score 0.892 in ~231 s)
python -B -m tem_twin3.column_oracle.server --level L2 --seed 110 --host 127.0.0.1 --port 8791 --budget 3000
python solve.py --level L2 --seed 110 --url http://127.0.0.1:8791 --out runs/L2_110.json --team "Z2 Probe"

# Local practice mode (when EDMORE + emtwin and pyyaml are available on PYTHONPATH)
python solve.py --level L1 --seed 11 --local --out runs/L1_11.json --team "Z2 Probe"
```

---

## Visual Walkthrough of Mechanisms and Results

| Physical Bottleneck & Tail-Risk Reversal | Per-Column L1 & L2 Trajectories & CRB Step-Down | Offline Replay & Interactive Dashboard |
| :---: | :---: | :---: |
| <img src="assets/gif2_accuracy_calibration_trap.gif" alt="Accuracy-Calibration Trap animation" width="100%"> | <img src="assets/gif3_l1_l2_trajectories_crb.gif" alt="Level 1 and Level 2 trajectories and Cramér-Rao step-down" width="100%"> | <img src="assets/gif4_replay_dashboard.gif" alt="Offline replay and unified interactive dashboard walkthrough" width="100%"> |

---

## Results on 40 Unseen Columns

All scores come from isolated blind evaluation on the **simulated 300 keV EDMORE/`emtwin` digital twin**; physical microscope transfer remains future experimental work. Across **40 unseen test columns** (20 Level 1 and 20 Level 2), all 140 runs completed; deployed open-loop static Fisher (**H2**) met strict convergence on 11/20 Level 1 and 13/20 Level 2 columns while keeping calibrated scores above `0.50` on all 40, using **1.32%** (`39.60 / 3,000.0`) of the Level 1 budget and **1.65%** (`49.50 / 3,000.0`) of the Level 2 budget.

### Level 1: Projection System (18 Parameters · 112 Binned Frames = 39.60 Acquisitions = 1.32%)

| Method (0.01 s, 8×8 binning) | Design (n = 10) | Calibration (n = 10, scale) | Unseen Score (n = 20) | Raw Total / Accuracy / Axial Error | ±2σ Coverage (Min) | Identifiability (Well / Coarse / Not) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blueprint baseline (0 acquisitions) | 0.434 / 1.447 mm | 0.432 (1.000) | 0.402 | 0.402 / 0.341 / 1.683 mm | 96.9% (88.9%) | 0.0/0.0/18.0 |
| Linear one-step *(design only)* | 0.220 / 4.391 mm | — | — | — | — | — |
| Fixed sweep *(baseline)* | 0.937 / 0.297 mm | 0.886 (3.044) | 0.883 | 0.887 / 0.900 / 0.571 mm | 94.4% (22.2%) | 11.8/3.9/2.4 |
| **Static Fisher (H2, *deployed*)** | 0.948 / 0.222 mm | **0.899** (3.319) | **0.895** | 0.901 / 0.915 / 0.447 mm | 92.5% (22.2%) | **12.1/4.6/1.3** |
| Active probing (H1) | 0.949 / 0.232 mm | 0.785 (23.836) | 0.831 | **0.919** / **0.936** / **0.325 mm** | 99.7% (94.4%) | 1.1/10.6/6.3 |
| Kernel-ridge warm-start *(design only)* | 0.945 / 0.262 mm (10/10) | — | — | — | — | — |

On unseen Level 1 columns, active probing (**H1**) lowered raw axial error by **43.1%** below fixed sweeps (`0.571` to `0.325 mm`; paired difference 95% CI `0.049–0.450 mm`; `15/20` wins; `0.936` accuracy, `0.919` raw total). However, one non-convergent calibration column (Column 29, chi-squared per valid residual `1983.3`; cause unresolved) raised its multiplier **6.4×** above leave-one-out (`3.711` to `23.836`, **7.2×** static Fisher's `3.319`), dropping its calibrated score to `0.831`. Selected on calibration before unseen evaluation (superseding the earlier design-phase active default recorded in `l1-holdback/results.json`), open-loop static Fisher (**H2**, scale `3.319`) led calibrated scoring at **0.895** (median `0.919`, all 20 above `0.50`, `11/20` converged, axial error `0.447 mm`, **21.7%** below fixed sweeps, paired difference 95% CI `−0.116 to +0.353 mm`, `10/20` axial wins, half-width error `0.0084 mm`, lens gain error `0.0011`, rotation error `0.135°`), winning `12/20` total and `17/20` interval scores over fixed sweeps (`0.883`). Identifiability averages step down from `18/0/0` idealized Cramér–Rao bounds to `14.9/3.1/0.0` uncalibrated Laplace estimates and `12.1/4.6/1.3` after split calibration.

### Level 2: Projection, Objective & Condenser (33 Parameters · 140 Binned Frames = 49.50 Acquisitions = 1.65%)

First-order paraxial replica bounds matched only `8/18` Level 1 (`8/6/4`), `17/33` Level 2, and `34/52` Level 3 reference labels, whereas camera-only paraxial analysis yielded `0/7/11` on Level 1 (while confirming aperture current and paired hysteresis sweeps lift Level 3 from `7` to `13`, compared to `3` for single-sweep control). Nonlinear 3D RK4 ray tracing matches the reference tracer at blueprint geometry (512 launch rays per setting) to **13.46 nm** at the specimen (`4.12 µrad` tilt, `7.21 µm` camera) and yields **33/0/0** idealized Cramér–Rao labels (reference `31/2/0` under different probe settings), while blind inversion executes a 19-ray stencil.

| Method (49.50 acquisitions except blueprint) | Design (n = 10) | Calibration (n = 10, scale) | Unseen Score (n = 20) | Raw Total / Accuracy / Axial Error | ±2σ Coverage (Min) | Identifiability (Well / Coarse / Not) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blueprint baseline (0 acquisitions) | 0.417 / 1.543 mm | 0.411 (1.000) | 0.433 | 0.433 / 0.393 / 1.480 mm | 97.1% (93.9%) | 0.0/0.0/33.0 |
| Fixed sweep *(baseline)* | 0.858 / 0.881 mm | 0.835 (3.230) | 0.857 | 0.876 / 0.883 / 0.614 mm | 98.2% (72.7%) | 18.1/6.4/8.5 |
| **Static Fisher (H2, *deployed*)** | 0.876 / 0.783 mm | **0.847** (2.913) | **0.877** | **0.899** / **0.902** / **0.497 mm** | 99.7% (93.9%) | **18.1/6.7/8.2** |

Deployed open-loop static Fisher (multiplier `2.913`, leave-one-out `1.650–3.146`; `10/10` exact order invariance at `0.000 mm` on Level 1 and Level 2 design columns) reached **0.877** calibrated (median `0.892`, range `0.736–0.939`, all 20 above `0.50`, `13/20` converged, `0.497 mm` axial error [median `0.317 mm`, `3.0×` drop], `0.0185 mm` width error, `0.00201` lens gain error, `0.035°` rotation error), beating fixed sweeps (`0.857`) on `13/20` total and `16/20` interval scores. Well/coarse/not counts step down from `33/0/0` idealized bounds to `22.1/10.9/0.0` uncalibrated estimates and `18.1/6.7/8.2` after split calibration.

### Exploratory Fourfold Reduced-Exposure Check (0.0025 s · Level 1 Design Columns, n = 10)

| Method (0.0025 s, 39.60 acquisitions) | 0.0025 s Raw Score | 0.01 s Baseline Score | 0.0025 s Axial Error | 0.0025 s Raw ±2σ Coverage |
| --- | ---: | ---: | ---: | ---: |
| Fixed sweep | 0.937 | 0.937 | 0.300 mm | 86.7% |
| Static Fisher *(deployed)* | 0.948 | 0.948 | 0.229 mm | 88.9% |
| Active probing | 0.948 | 0.949 | 0.237 mm | 90.6% |

Reducing exposure fourfold on ten Level 1 design columns (`1.56×10⁷` mean electrons/frame, zero clipped frames) shifted mean scores by less than `0.001`, suggesting optimization error outweighs shot noise within this `8×8`-binned regime.

---

## Method Architecture and Official CLI Verification

```mermaid
flowchart LR
    O[("Simulated 300 keV TEM Column<br/>(Local HTTP ColumnClient)")]:::data --> M["Open-Loop Fisher Probe Schedule<br/>(L1: 112 frames; L2: 136 out + 4 grating)"]:::code
    M --> F["19-Ray Smooth 3D Relativistic<br/>Forward Model"]:::code
    F --> S["Damped Gauss-Newton Inversion<br/>(Static Fisher Default L1/L2)"]:::code
    S --> C["Apply Split-Calibrated Scale<br/>(L1: 3.319; L2: 2.913)"]:::gate
    C --> R(["Estimates, Calibrated 1σ &<br/>well / coarse / not Tiers"]):::result
    H[["Isolated Evaluator<br/>(Hidden Column Truth)"]]:::hidden -. "scores only after run ends" .-> R

    classDef data fill:#ddf4ff,stroke:#0969da,color:#0a3069
    classDef code fill:#f6f8fa,stroke:#57606a,color:#24292f
    classDef gate fill:#fff8c5,stroke:#9a6700,color:#4d2d00
    classDef result fill:#dafbe1,stroke:#1a7f37,color:#0b3d17
    classDef hidden fill:#fbefff,stroke:#8250df,color:#3e1f79
```

Tested against a local HTTP instance of `tem_twin3.column_oracle.server`, `solve.py` completed Level 1 (seed 11: `201.4 s`, `39.598` acquisitions, score `0.9048`, `12/6/0`, `2.52e-8` parity with `--local`), Level 2 (seed 110: `230.9 s`, `49.497` acquisitions, score `0.8922`, accuracy `0.940`, tiers `18/4/11`, zero label mismatches; prior isolated run scored `0.8818`, accuracy `0.876`, tiers `20/12/1` with identical command sequence, discrepancy cause unlogged), and a `0.297 s` short-deadline fallback (`--time-limit 60`, exact blueprint `0.4156`). In a fresh CPU virtual environment from the exported release tree, `215` offline tests passed (`4` optional tests skipped, `0` failed), `make dashboard` rebuilt the unified dashboard byte-identically in under `1 s`, and `solve.py --local` replayed Level 1 (`184.2 s`, `0.9048`) and Level 2 fallback (`0.144 s`).

---

## Environment, Dependencies, and Model Weights

| Component / Package | Tested Version | Role | License |
| --- | --- | --- | --- |
| **Model Weights** | **None (`0` weight files)** | Pure-physics 3D RK4 solver; pre-calibrated scalar multipliers (`3.319` L1, `2.913` L2) live in [`src/mic_agent/column_calibration_locked.json`](src/mic_agent/column_calibration_locked.json) | MIT |
| Python | 3.12 (tested on 3.12.9 & 3.12.13, Linux x86_64) | Runtime (`>=3.10` in [`pyproject.toml`](pyproject.toml)) | PSF |
| `numpy` | 2.5.5 | Array math, ray quadrature, Fisher matrices | BSD-3-Clause |
| `scipy` | 1.18.1 | Linear algebra, Schur complements, optimization | BSD-3-Clause |
| `numba` | 0.68.1 | JIT-accelerated 19-ray 3D RK4 propagator | BSD-2-Clause |
| `jsonschema` | 4.26.0 | Submission and tool schema validation in `solve.py` | MIT |
| `matplotlib` | 3.11.2 | Optional figure generation | PSF-based |
| `pytest` *(optional `[test]`)* | 9.2.0 | Offline adapter, Level 2 RK4, stats, and dashboard tests | MIT |
| External Simulator *(optional)* | `EDMORE@82263a15`, `MLM3_Challenges@7043f1dd`, `pyyaml 6.0.5` | Full local simulator reproduction only (installed separately, never vendored) | Apache-2.0 / MIT |

---

## Scope and Empirical Boundaries

1. **Simulated digital-twin scope:** All evaluations run on the simulated 300 keV EDMORE/`emtwin` digital twin. Physical Titan 300 or JEOL columns introduce detector point-spread functions, thermal drift, and minor-loop hysteresis requiring future hardware validation.
2. **Finite-sample confidence intervals:** Paired raw score 95% confidence intervals over fixed sweeps span zero at `n = 20` (Level 1 score: `−0.039` to `+0.059` static, `−0.013` to `+0.075` active; static axial difference `−0.116` to `+0.353 mm`, `10/20` wins; Level 2: `−0.018` to `+0.059` score, `−0.140` to `+0.346 mm` axial, sign test `p = 0.26`).
3. **Outlier tails, conservative coverage, and fit limits:** One scalar multiplier couples calibration outliers to calibrated utility (Level 1 active Column 29 lifted scale to `23.836` at chi-squared per valid residual `1983.3`; two Level 2 calibration columns lifted scale from leave-one-out `1.65/1.93` to `2.913`, giving `99.7%` coverage). Static Fisher missed Level 1 Column 30 (converged local minimum: `0.649`, `1.748 mm`) and Column 33 (did not meet convergence criterion within 30 iterations: `0.681`, chi-squared per valid residual `17.62`), while Level 2 Column 143 converged to a local minimum (`1.93 mm`, chi-squared per valid residual `4.65`, `0.736`, `100%` coverage).
4. **Level 3 scope:** At Level 3 (52 parameters), `solve.py` returns the blueprint baseline and prior uncertainties; full Level 3 reconstruction remains future work.

---

## Repository Layout

```text
├── solve.py                                 # Official organizer CLI (--level L1|L2, --seed --url --out --team; Level 3 blueprint)
├── Makefile                                 # One-command CPU workflow: make install / replay / verify-stats / dashboard / test
├── assets/                                  # 4 compact MIT dynamic GIFs + assets/figures/ (3 PNGs for byte-identical dashboard replay)
├── docs/dashboard/index.html                # Unified, tabbed standalone HTML Detailed Online Dashboard (GitHub Pages)
├── src/mic_agent/
│   ├── column_calibration_locked.json       # Pre-calibrated Level 1 (3.319) & Level 2 (2.913) multipliers & SHA-256 metadata
│   ├── policies/column_inversion.py         # Level 1 19-ray 3D RK4 solver, static/active Fisher design & kernel-ridge warm-start
│   ├── policies/column_l2_rk4.py            # Level 2 (33-parameter) 3D RK4 propagator, CRB & open-loop Fisher solver
│   ├── column_instrument.py                 # Isolated evaluator boundary & pinned simulator bridge
│   └── column_submission_adapter.py         # Native ColumnClient / ColumnOracle adapter & calibrated JSON export
├── scripts/
│   ├── build_column_2_4_dashboard.py        # Unified tabbed & single-level standalone HTML dashboard builder (< 1 s)
│   ├── verify_column_2_4_stats.py           # Deterministic stats & mutation verifier against shipped bench/results/ JSONs
│   ├── verify_column_2_4_l2_parity.py       # Zero-acquisition Level 2 3D-RK4 parity & Cramér–Rao verification
│   └── submit_column_2_4.py                 # Submission helper & calibration utilities
├── bench/                                   # Protocol & archived Level 1 + Level 2 evaluation receipts (JSON, summaries, notes)
├── tests/                                   # Offline adapter, Level 2 RK4 & dashboard tests (pytest)
├── pyproject.toml                           # Package metadata & CPU-only dependencies (v1.0.0)
└── LICENSE                                  # MIT (own repository code; Copyright (c) 2026 Okayama University)
```

---

## Acknowledgments and License

- **Challenge 2.4 Organizers:** Christoph Koch, Manish Kumar, Meng Zhao, Hüseyin Celik, and Tolga Wagner (Humboldt University of Berlin) for the Titan 300 digital twin and benchmark.
- **Literature Roadmap:** Literature discovery during method design surfaced *van Hulst et al. (2026)* (*Mechatronics* 117, 103529), *Jehle et al. (2026)* (*Ultramicroscopy* 284, 114379), *Ma et al. (2025)* (*Ultramicroscopy* 273, 114138), and *Dwyer et al. (2024)* (*Phys. Rev. B* 110, 024110).
- **License:** Own repository code and visuals are MIT-licensed (`Copyright (c) 2026 Okayama University`). Upstream EDMORE and `MLM3_Challenges` components are Apache-2.0 and remain external dependencies.
