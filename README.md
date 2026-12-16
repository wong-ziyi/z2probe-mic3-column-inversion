<div align="center">

# Nonlinear 3D Ray-Tracing Column Inversion (Simulated 300 keV TEM)

**Reconstructing hidden simulated 300 keV projection (`L1`, `18p`) and upper-plus-lower (`L2`, `33p`) columns with calibration-locked uncertainty at `1.32%` / `1.65%` of the official acquisition budget**

Challenge 2.4 · Machine Learning for Microscopy Hackathon 3 (December 2026)

[![CI](https://img.shields.io/github/actions/workflow/status/wong-ziyi/z2probe-mic3-column-inversion/ci.yml?branch=main&label=CI)](https://github.com/wong-ziyi/z2probe-mic3-column-inversion/actions/workflows/ci.yml)
[![Release v{{TBD:VERSION}}](https://img.shields.io/static/v1?label=release&message=v{{TBD:VERSION}}&color=0969da)](https://github.com/wong-ziyi/z2probe-mic3-column-inversion/releases/tag/v{{TBD:VERSION}})
[![License: MIT (own code)](https://img.shields.io/badge/license-MIT%20(own%20code)-2da44e)](LICENSE)
[![Python 3.10–3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-3776ab)](pyproject.toml)
[![Reviewer Dashboard](https://img.shields.io/badge/dashboard-live-8250df)]({{TBD:PAGES_URL}})

[Two-Minute Video]({{TBD:VIDEO_URL}}) · [Two-Page Paper]({{TBD:PAPER_URL}}) · [Live Reviewer Dashboard]({{TBD:PAGES_URL}}) · [Quick Start](#quick-start-verified-cpu-replay) · [Dependencies](#environment-and-dependencies) · [Scope and Limits](#what-does-not-work-and-scope)

</div>

---

## Headline Results

All scores come from isolated blind evaluation on the **simulated 300 keV EDMORE/`emtwin` ray-traced digital twin** (internal parity against an unvalidated reference simulator; physical microscope transfer untested). Under $\max(1, \lfloor t_{\text{exp}}/5.0 \rfloor)/\sqrt{\text{binning}}$, `112` L1 frames (`0.01 s`, `binning = 8`) cost **`39.60` full acquisitions (`1.32%` of `3,000.0`)** and `140` L2 frames cost **`49.50` (`1.65%`)**. Across **40 unseen held-out columns** (`20` L1 + `20` L2, `140/140` completed episodes, `0` failures), our deployed static Fisher solvers hit **`0 / 40`** columns below `0.50`.

### L1 Projection Column (`18` Parameters · `39.60` Full Acq. = `1.32%`)

| Method (`0.01 s`, `binning = 8`) | Dev (`n=10`) | Cal (`n=10`, Locked `c`) | Held-Out Cal (`n=20`) | Held-Out Raw Total / Acc / `z` MAE | Held-Out Cal `±2σ` Cov (Min) | Held-Out Cal Ident (`W/C/N`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nominal blueprint (`0` acq.) | `0.434` / `1.447 mm` | `0.432` (`c=1.000`) | `0.402` | `0.402` / `0.341` / `1.683 mm` | `96.9%` (`88.9%`) | `0.0/0.0/18.0` |
| Linear one-step *(dev-only)* | `0.220` / `4.391 mm` | Dev-only | Dev-only | Dev-only | Dev-only | Dev-only |
| Fixed-sweep GN *(baseline)* | `0.937` / `0.297 mm` | `0.886` (`c=3.044`) | `0.883` | `0.887` / `0.900` / `0.571 mm` | `94.4%` (`22.2%`) | `11.8/3.9/2.4` |
| **Static Fisher GN *(deployed default)*** | `0.948` / `0.222 mm` | **`0.899`** (`c=3.319`) | **`0.895`** | `0.901` / `0.915` / `0.447 mm` | `92.5%` (`22.2%`) | **`12.1/4.6/1.3`** |
| Active A-optimal GN *(orig. default)* | `0.949` / `0.232 mm` | `0.785` (`c=23.836`) | `0.831` | **`0.919`** / **`0.936`** / **`0.325 mm`** | `99.7%` (`94.4%`) | `1.1/10.6/6.3` |
| Hybrid KRR/Ridge *(dev-only)* | `0.945` / `0.262 mm` (`10/10`) | Dev-only | Dev-only | Dev-only | Dev-only | Dev-only |

- **L1 selection & trade-off (`n = 20` held-out, `80/80`, `0` failures):** `active_a_optimal` was our original pre-calibration frozen default; after calibration outlier `seed 29` (`χ²/valid = 1983.3`) inflated its multiplier to `c = 23.836`, we switched post-hoc on `calibration_dev (20–29)` to open-loop **`gauss_newton_static_fisher_order` (`c = 3.319`)**—coordinator-attested mid-run (`43/80` running, zero holdback scores inspected) prior to unblinding. On unseen holdback, `static_fisher_order` confirmed **`#1` calibrated total `0.895`** (median `0.919`, `0/20 < 0.50`, `11/20` converged, half-width `0.0084 mm`, lens gain `0.0011`, rotation `0.135°`), beating `fixed_sweep` (`0.883`) on `12/20` calibrated totals (`17/20` calibrated intervals). Identifiability reconciliation: nominal CRB **`18/0/0`** → realized raw Laplace **`14.9/3.1/0.0`** → locked calibrated **`12.1/4.6/1.3`**, absorbing non-shot-noise forward-model mismatch. Active A-optimal led raw precision (**`0.936`** acc, **`0.919`** total, `+43.1%` axial gain **vs fixed sweeps**, 95% CI `[+0.049, +0.450] mm`, `15/20` wins) yet ranked `#3` calibrated (`0.831`).

### L2 Full Projection + Condenser/Objective Column (`33` Parameters · `49.50` Full Acq. = `1.65%`)

Zero-seed first-order paraxial CRB served as a negative control (`L1: 0/7/11`; `8/18` L1, `17/33` L2, `34/52` L3 match) while showing aperture `beam_current_A` + paired hysteresis sweeps lift L3 `7 → 13` (`3` ascending-only). Clean-room 3D RK4 matches pinned `RaySim` at nominal geometry (`x = 0`) to **`13.46 nm`** specimen (`4.12 µrad` tilt, `7.21 µm` camera) and yields **`18/0/0`** L1 and **`33/0/0`** nominal (`x = 0`) idealized L2 CRB (reference `31/2/0` under different probes/noise). Frozen `column_l2_rk4.py` was evaluated sequentially on `design_dev (110–119)`, single-shot `calibration_dev (120–129)` (pre-registered primary `l2_rk4_static_fisher`), and single-shot unseen `internal_holdback (130–149, 60/60, 0 failures)`:

| Method (`49.50` full acq. except nominal) | Dev (`110–119`, `n=10`) | Cal (`120–129`, Locked `c`) | Held-Out Cal (`130–149`, `n=20`) | Held-Out Raw Total / Acc / `z` MAE | Held-Out Cal `±2σ` Cov (Min) | Held-Out Cal Ident (`W/C/N`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nominal blueprint (`0` acq.) | `0.417` / `1.543 mm` | `0.411` (`c=1.000`) | `0.433` | `0.433` / `0.393` / `1.480 mm` | `97.1%` (`93.9%`) | `0.0/0.0/33.0` |
| `l2_rk4_fixed_sweep` *(baseline)* | `0.858` / `0.881 mm` | `0.835` (`c=3.230`) | `0.857` | `0.876` / `0.883` / `0.614 mm` | `98.2%` (`72.7%`) | `18.1/6.4/8.5` |
| **`l2_rk4_static_fisher` *(deployed default)*** | `0.876` / `0.783 mm` | **`0.847`** (`c=2.913`) | **`0.877`** | **`0.899`** / **`0.902`** / **`0.497 mm`** | `99.7%` (`93.9%`) | **`18.1/6.7/8.2`** |

- **L2 unseen holdback outcome & 4 explicit caveats (`n = 20`, `60/60`, `0` failures):** Pre-registered `l2_rk4_static_fisher` (`c = 2.913`, LOO `[1.650, 3.146]`; `10/10` bit-exact dev invariance `0.000 mm`) confirmed `#1` calibrated total **`0.877`** (median `0.892`, range `0.736..0.939`, `0/20 < 0.50`, `13/20` converged, `0.497 mm` axial MAE [median `0.318 mm`, `3.0×` drop], `0.0185 mm` half-width, `0.00201` lens gain, `0.035°` rotation), beating `l2_rk4_fixed_sweep` (`0.857`, `13/20` cal total wins, `16/20` cal interval wins). Four transparent caveats:
  1. **Paired CIs span zero:** Raw `Δz = +0.116 mm` (`+19.0%`, 95% CI `[-0.140, +0.346] mm`, `13/20` axial wins, two-sided sign test `p = 0.26`) and raw `ΔTotal = +0.023` (95% CI `[-0.018, +0.059]`) span zero at `n = 20`, and early screening (`130–134`) failed (`+10.5%`, `3/5` wins).
  2. **Conservative `99.7%` over-coverage (`min 93.9%`):** Two high-leverage calibration columns (`120–129`) lifted `c_L2` from LOO `1.65 / 1.93` to `2.913`.
  3. **Three-tier identifiability shift:** Nominal `x = 0` idealized CRB **`33/0/0`** → realized raw holdback Laplace **`22.1/10.9/0.0`** → locked calibrated submission **`18.1/6.7/8.2`** (`18.15/6.70/8.15`).
  4. **Silent local-basin outlier (`Seed 143`):** Converged (`χ²/valid = 4.65`) yet landed at `z = 1.93 mm` and worst calibrated score **`0.736`** (`100%` cal cov).

### Non-Blocking 4× Low-Dose Sensitivity Control (`0.0025 s` · `L1 Dev n = 10`)

Reported strictly as a non-blocking sensitivity control on `L1 dev n = 10` (`1.56×10⁷` mean e⁻/frame, `0` clipped frames across `30/30` runs):

| Arm (`0.0025 s`, `39.60` full acq.) | `0.0025 s` Raw Total | `0.01 s` Baseline Total | `0.0025 s` Axial `z` MAE | `0.0025 s` Raw `±2σ` Cov |
| --- | ---: | ---: | ---: | ---: |
| Fixed-sweep GN | `0.937` | `0.937` | `0.300 mm` | `86.7%` |
| Static Fisher GN *(default)* | `0.948` | `0.948` | `0.229 mm` | `88.9%` |
| Active A-optimal GN | `0.948` | `0.949` | `0.237 mm` | `90.6%` |

Cutting exposure `4×` changes total score by `< 0.001`, showing dose-insensitivity consistent with non-shot-noise forward-model mismatch dominating at `binning = 8`.

---

## How It Works

```mermaid
flowchart LR
    O[("Simulated 300 keV TEM Column\n(Headless HTTP ColumnClient)")]:::data --> M["Acquire 4-Frame Block\n(specimen out/in + deflectors + HT)"]:::code
    M --> F["19-Ray Smooth 3D Relativistic\nForward Model (12 Observables)"]:::code
    F --> S["Levenberg-Marquardt Inversion\n(Static Fisher Default L1/L2)"]:::code
    S --> D{"Budget & Time Left?"}:::gate
    D -- "yes: next Fisher probe" --> M
    D -- "no: scale sigma_cal = c·s_raw" --> R(["Estimates, sigma_cal &\nConsistent well / coarse / not"]) :::result
    H[["Isolated Evaluator\n(Hidden Column Truth)"]]:::hidden -. "scores only after run ends" .-> R

    classDef data fill:#ddf4ff,stroke:#0969da,color:#0a3069
    classDef code fill:#f6f8fa,stroke:#57606a,color:#24292f
    classDef gate fill:#fff8c5,stroke:#9a6700,color:#4d2d00
    classDef result fill:#dafbe1,stroke:#1a7f37,color:#0b3d17
    classDef hidden fill:#fbefff,stroke:#8250df,color:#3e1f79
```

1. **Smooth 3D forward physics:** Deterministic 19-ray relativistic Glaser/multipole propagator with $C^1$ Hermite tail tapering mapping lens and deflector commands into 12 smooth beam and `463 nm` cross-grating observables.
2. **Offline & online Fisher design:** Motivated by *van Hulst et al. (2026)* (retrieved via Valency MCP), we deploy open-loop static Fisher ordering as the locked default on both `L1` and `L2` in `solve.py`, benchmarked against fixed sweeps and (on L1) active A-optimal ($\min\operatorname{tr}(S^{-1})$).
3. **Self-consistent calibration-locked uncertainty:** Scalar `c >= 1` is locked on separate 10-column calibration splits (`L1: 20–29`, `c = 3.319`; `L2: 120–129`, `c = 2.913`) before evaluating once on 20 unseen held-out columns (`30–49` and `130–149`). Submitted `sigma = sigma_cal` and `well / coarse / not` labels both derive from `sigma_cal / prior_sigma`. **`L3` (`52p`) is intentionally nominal-only** (`uncalibrated_nominal_only_levels: ["L3"]`) — we ship fully validated `L1` + `L2` solvers rather than an uncalibrated `L3` policy.
4. **Official organiser CLI (`solve.py`) & clean-clone replay:** Supports both `--level L1` (`gauss_newton_static_fisher_order`, `c = 3.319`) and `--level L2` (`l2_rk4_static_fisher`, `c = 2.913`) with startup nominal fallback JSON (`< 0.2 s`) and atomic wall-clock writes. Verified live over loopback HTTP `--url` against `tem_twin3.column_oracle.server` on **both** L1 seed 11 (`201.4 s`, `39.598` acq., upstream `total = 0.9048`, `12/6/0`, `2.52e-8` parity vs `--local`; earlier L1 smoke `198.4 s`, `1.92e-8`) and L2 seed 110 (`230.9 s`, `49.497` acq., upstream `total = 0.8922`, `18/4/11`, `0` mismatches; note HTTP vs isolated-sandbox Seed 110 showed smaller axial errors alongside wider `z` sigmas while sharing bit-exact `140`-frame acquisition steps), plus a `0.297 s` short-deadline fallback (`--time-limit 60`, `0` acq., exact nominal `0.4156`). A clean-room MIT export (`57` files, `0` audit/licence findings) verified in a fresh isolated venv passed `195` offline tests (`2.58 s`, `2` workbench-only skips), rebuilt zero-CDN L1/L2 dashboards (`0.15–0.16 s`), and replayed `solve.py --local` (`L1 184.2 s`, `0.9048`; `L2` fallback `0.144 s`). Frozen policy SHA-256 digests in `column_calibration_locked.json` are verified in offline CI/tests (rather than runtime hard-fail, for cross-platform CRLF safety).

---

## Quick Start (Verified CPU Replay)

Verify the submission adapter, locked calibration contract, and calibrated 5-panel offline HTML Reviewer Dashboards on CPU with zero external downloads:

```bash
git clone https://github.com/wong-ziyi/z2probe-mic3-column-inversion.git
cd z2probe-mic3-column-inversion
python -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"

# Tier 1a: Offline contract & dashboard unit tests (measured fresh-venv clean clone: 195 passed, 2 skipped in 2.58 s; workbench: 197 passed in 3.8 s)
pytest -q tests/test_column_2_4_dashboard.py tests/test_column_submission_adapter.py

# Tier 1b: Build standalone zero-CDN 5-panel HTML Reviewer Dashboards (measured fresh-venv: 0.15–0.16 s each)
python scripts/build_column_2_4_dashboard.py \
  --results bench/results/2026-12-16-column-2-4-l1-holdback/results.json \
  --out runs/replay/l1_review.html
python scripts/build_column_2_4_dashboard.py \
  --results bench/results/2026-12-16-column-2-4-l2-holdback/results.json \
  --out runs/replay/l2_review.html
```

*(Full offline column test suite across physics, RK4, isolation, CRB, adapter, and dashboard: `pytest -q tests/test_column*.py` — 443 tests collected; includes Numba JIT compilation on first run.)*

### Tier 2: Official Organiser Server & Local Oracle Mode

```bash
# Official challenge invocation against headless HTTP server (1.5 h wall-clock safe)
python solve.py --level L1 --seed 1000 --url http://127.0.0.1:8790 --out L1_1000.json --team "Z2 Probe"
python solve.py --level L2 --seed 2000 --url http://127.0.0.1:8790 --out L2_2000.json --team "Z2 Probe"

# Local practice mode (requires isolated EDMORE + emtwin oracle venv on PYTHONPATH)
python solve.py --level L1 --seed 11 --local --out runs/L1_11.json --team "Z2 Probe"
python solve.py --level L2 --seed 110 --local --out runs/L2_110.json --team "Z2 Probe"
```

---

## Environment and Dependencies

### Layer 1 — Core Solver, Official `solve.py` & Reviewer Dashboard (Lightweight CPU-Only)

| Package | Min / Pinned Version | Role | Licence |
| --- | --- | --- | --- |
| Python | `3.10 – 3.12` (tested `3.12.13`, Linux x86_64) | Runtime | PSF |
| `numpy` | `>=1.26` (locked `2.2.6`) | Array math, ray quadrature, Fisher matrices | BSD-3-Clause |
| `scipy` | `>=1.12` (locked `1.15.3`) | Linear algebra, Schur complements, optimization | BSD-3-Clause |
| `numba` / `llvmlite` | `>=0.60` (locked `0.61.2` / `0.44.0`) | JIT-accelerated 19-ray 3D RK4 propagator | BSD-2-Clause |
| `jsonschema` | `>=4.20` | Strict submission & tool schema validation in `solve.py` | MIT |
| `matplotlib` | `>=3.8` | Publication figures (optional for core solver) | PSF-based |
| `pytest` *(dev/test)* | `>=8.0` | Offline unit, isolation, adapter & dashboard tests | MIT |

Exact pinned lockfile: [`requirements-lock.txt`](requirements-lock.txt) *(no GPU, no PyTorch, no external web CDNs required)*.

### Layer 2 — Optional Isolated Digital Twin (Full Oracle Reproduction Only)

Install the upstream simulator in a **separate** environment:
- **EDMORE (`emtwin`)**: pinned commit `82263a15a1d7be477c970e7fa24680b154ec2aea` (Apache-2.0, external dependency, never vendored)
- **MLM3_Challenges**: pinned commit `a0e4aeb` / `7043f1dde98d5efa0c4d75bc4a541c51acc56750` (Apache-2.0, external dependency)
- Additional oracle-env package: `pyyaml==6.0.2` (MIT)

### Calibration & Artifact Files

The core 3D physics + static Fisher solver requires **no pretrained neural weights**; locked calibration constants (`c = 3.319` for L1 `gauss_newton_static_fisher_order`, `c = 2.913` for L2 `l2_rk4_static_fisher`; `L3` intentionally nominal-only) reside in `src/mic_agent/column_calibration_locked.json`. Optional large artifacts, if ever shipped outside Git, follow a **Hugging Face Hub** commit-SHA + SHA-256 manifest policy (`artifacts/manifest.json`), with Google Drive kept strictly as an optional human backup mirror.

---

## What Does Not Work and Scope

- **Simulated digital-twin boundary:** All evaluations run on the simulated 300 keV EDMORE/`emtwin` twin (internal parity against an unvalidated reference simulator). Physical Titan 300 or JEOL columns add unmodelled detector PSF, thermal drift, and minor-loop hysteresis not tested here.
- **L3 intentionally nominal-only:** We ship validated, calibration-locked 3D RK4 solvers for `L1` (`18p`) and `L2` (`33p`); `L3` (`52p`, including aperture shadowing & hysteresis parameters) stays intentionally nominal-only in `solve.py` rather than shipping an uncalibrated solver.
- **First-order paraxial limits:** Zero-seed first-order paraxial CRB failed to match the ray-traced reference tables (`8/18` L1, `17/33` L2, `34/52` L3), proving upper-column identifiability and inversion require full 3D ray tracing.
- **Calibration tail sensitivity, over-coverage & silent basins:** Global scalar `c` couples heavy-tailed outliers directly to calibrated utility (`L1 active_a` seed 29 `χ² = 1983.3` inflated `c` to `23.836`; `L2 static_fisher` two high-leverage calibration columns lifted `c` from LOO `1.65/1.93` to `2.913`, yielding conservative `99.7%` holdback coverage). Static Fisher convergence was `11/20` on L1 holdback (misses on seeds 30 `0.649` & 33 `0.681`, `χ² = 17.62`) and `13/20` on L2 holdback (silent local basin on converged **seed 143**, `z = 1.93 mm`, min cal `0.736`).
- **Finite-sample uncertainty & screening failures:** Paired raw `ΔTotal` 95% CIs vs fixed sweeps span zero (`L1 n=20`: `[-0.039, +0.059]` static, `[-0.013, +0.075]` active; `L2 n=20`: `[-0.018, +0.059]`, `Δz [-0.140, +0.346] mm`, sign test `p = 0.26`), and early 5-seed screening failed on `10–14` (`+0.0197`), `30–34` (`cov -0.033`), and `130–134` (`+10.5%`, `3/5` wins).

---

## Repository Layout

```text
├── solve.py                                 # Official organiser CLI (--level L1|L2, --seed --url --out --team, 1.5 h safe; L3 nominal-only)
├── src/mic_agent/
│   ├── column_calibration_locked.json       # Locked L1 (c=3.319) & L2 (c=2.913) calibration scalars + policy SHA-256 metadata
│   ├── policies/column_inversion.py         # L1 19-ray 3D RK4 solver, static/active Fisher design, KRR/Ridge
│   ├── policies/column_l2_rk4.py            # L2 (33p) 3D RK4 propagator, CRB & open-loop Fisher solver
│   ├── column_instrument.py                 # Isolated evaluator boundary & pinned oracle bridge
│   └── column_submission_adapter.py         # Native ColumnClient / ColumnOracle adapter & calibrated label export
├── scripts/
│   ├── run_column_2_4.py                    # Frozen-protocol benchmark runner & calibration_c lock
│   ├── verify_column_2_4_l2_parity.py       # Zero-seed L2 3D-RK4 parity, CRB & synthetic verification
│   └── build_column_2_4_dashboard.py        # Zero-CDN 5-panel calibrated HTML Reviewer Dashboard (~0.3 s)
├── bench/                                   # Frozen protocol & committed L1 + L2 evaluation archives
├── tests/                                   # Offline unit, isolation, adapter & dashboard tests (pytest)
├── requirements-lock.txt                    # Exact pinned CPU dependency lockfile
└── LICENSE                                  # MIT (own repository code; Copyright (c) 2026 Okayama University)
```

---

## Literature Lineage & Acknowledgements

- **Valency MCP (`https://mcp.valency.io/`):** Used during method design to surface *van Hulst et al. (2026)* (*Mechatronics* 117, 103529 — offline and active A-optimal TEM beam-tilt scheduling), *Jehle et al. (2026)* (*Ultramicroscopy* 284, 114379 — dose-scaled CRLB floor), and *Dwyer et al. (2024)* (*Phys. Rev. B* 110, 024110 — zero-frequency Fisher nullspace).
- **Challenge 2.4 Organisers:** Christoph Koch, Manish Kumar, Meng Zhao, Hüseyin Celik, and Tolga Wagner (Humboldt University of Berlin) for the EDMORE 300 keV column twin and benchmark.
- **Licence:** Our own repository code is MIT-licensed (`Copyright (c) 2026 Okayama University`). Upstream EDMORE / `MLM3_Challenges` components are Apache-2.0 and remain external dependencies.
