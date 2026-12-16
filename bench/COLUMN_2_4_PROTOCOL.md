# Challenge 2.4 (`L1`) Development Protocol — Freeze Before First Real Seed

**Frozen 2026-12-15 (JST) on branch `member2` (`DEC-39` Gate `G1` signed off by member #2; zero real columns opened and zero `ColumnOracle` acquisitions spent prior to this freeze).**

> **Digital-Twin & Evidence Disclosure (`B-8`):** Every column image, transfer map, and hidden truth value comes from the pinned upstream EDMORE / `emtwin` `ColumnOracle` simulator (`Glaser` Runge–Kutta ray tracing, cubic/quintic polynomial transfer maps with a `1.5 µm` RMS tolerance falling back to `8,192` directly traced rays, and BM-Ceta Poisson histograms of a `463 nm` cross grating on `[001]` Au scattering `25%` into `{200}`). All results establish behavior on this digital twin only; no physical Titan 300 or JEOL hardware transfer is claimed or measured.

---

## 1. Scope, Environment Pin, and Evaluator Boundary (`B-4`, `L-3`, `Gate G1`)

- **Isolation & Gate `G1` enforcement (`src/mic_agent/column_instrument.py`):**
  - Default `ENABLED_BACKENDS` remains `frozenset({'fake_sentinel'})`.
  - Opening `PRACTICE_BACKEND` (`'pinned_oracle'`) requires both:
    1. **`PinnedOracleConfig` (`L-3`):** an isolated Python interpreter in its own virtual environment (no `mic_agent` package or `.pth` exposure) running `python -I -B`, with a fresh per-episode/per-arm/per-process tmpfs `NUMBA_CACHE_DIR` (`_on_tmpfs` verified) and clean environment (`NUMBA_NUM_THREADS` explicitly bounded in `1..64`; `EDMORE_EMTWIN` unset).
    2. **`GateG1Approval`:** explicit SHA-256 (`approved_policy_sha256`) and `approved_entrypoint` checked via `hmac.compare_digest` by the evaluator inside `run_isolated_column_policy` before any oracle worker or cache directory is created; `IsolatedColumnResult.policy_sha256` and `gate_g1_verified` record the evaluator's own hash of the exact UTF-8 source bytes transmitted into `bwrap`. Direct `SubprocessOracleBridge` / `ColumnInstrument` calls run trusted evaluator code only and must never execute unreviewed policy scripts.
- **Pinned upstream dependencies (never modified or vendored):**
  - `EDMORE` commit `82263a15a1d7be477c970e7fa24680b154ec2aea` — 11 runtime files checked by `git rev-parse HEAD`, clean `git status --porcelain`, non-symlink traversal, and exact SHA-256 inside both `validate_pinned_oracle_config` and the worker bootstrap (`PINNED_EDMORE_FILES`).
  - `MLM3_Challenges` commit `7043f1dde98d5efa0c4d75bc4a541c51acc56750`.
  - Policy process sandbox (`bubblewrap`): new user, PID, mount, network, IPC, and UTS namespaces; read-only base interpreter and reviewed packages only (`POLICY_ALLOWED_PACKAGES = {'numpy', 'scipy', 'numba', 'llvmlite'}`). No `oracle`, `scorer`, `mic_agent`, `tem_twin3`, or `emtwin` importable inside policy code.

---

## 2. Seed Registry & Split Discipline (`B-1`, `B-2`, `B-3`)

| Level | Status / Split | Seeds | Governance & Hash |
| --- | --- | --- | --- |
| `L1` | **Permanently burned** | `0–4` | Denied by `_deny_seed` (`584` pre-kickoff selection acquisitions; seed `3` initialized for EDMORE card). Never re-used. |
| `L1` | **Quarantined** | `5–9` | Denied by `_deny_seed` (low example IDs treated as potentially exposed). |
| `L1` | **`design_dev`** | `10–19` | Primary dev exploration, ablations, and solver/ML feature development (`n = 10` pairs). Private manifest SHA-256 `0e0a1eb602742ab0d73f8306c4753d953cb1fd659fb724e1ed00f63dc45d4f52`. |
| `L1` | **`calibration_dev`** | `20–29` | Reserved strictly for post-selection uncertainty multiplier calibration (`c`). Never guides model/design selection. Private manifest SHA-256 `442442b95611a7937ba425be116546080556f6dccee29060a15c9a52fcc80f47`. |
| `L1` | **`internal_holdback`** | `30–49` | Sealed practice holdback; evaluated **once** per frozen arm after `c` is locked (`n = 20` pairs). |
| `L2` | Locked (`design` / `cal` / `holdback`) | `110–119` / `120–129` / `130–149` | Remains unopened until `L1` clears Gate H3 and `L2` transport updates are verified on synthetic/nominal physics. |
| `L3` | Locked (`design` / `cal` / `holdback`) | `210–219` / `220–229` / `230–249` | Remains unopened until `L1` (and `L2` timing/hysteresis protocol) clears. |
| Any | Secret / organizer / unlisted | `>= 1000`, `< 0`, non-block IDs | Refused at both evaluator manifest/seed gate and oracle worker gate (`MIC_BENCH_SALT` also refused everywhere). |
| Any | Fresh amendment block | None (`fresh: []`) | Any future amendment (`B-2`) must mint newly registered, untouched practice IDs; historical runs are never re-scored (`B-3`). |

> **Identity Pre-check Disclosure (`P-2`):** The initial `scan_identities` (`tol = 1e-9`) check ran on `80` nominal-physics surrogate rows matching the `L1` schema with zero real seeds opened. Immediately after completing the first `gauss_newton_fixed_sweep` run on `L1 design_dev` (`10–19`), `scan_identities` must be re-run on those actual `design_dev` residual/input rows before training any learned component.

---

## 3. Experimental Design & Candidate Arms (`B-5`, `DEC-39`)

### 3.1 Matched Acquisition Budget & Probe Structure (`L1`, 18 hidden scalars)
- **Budget:** `28 × 4 = 112` camera acquisitions per `(column, arm)` (`1.12 s` integrated exposure at `exposure_s = 0.01`, `binning = 8`, `512 × 512` `uint32`). No free retries; frames failing `quality_ok` (`total_counts < 100`) stay charged.
- **Candidate pool:** deterministic low-discrepancy pool of `64` `(diffraction_lens, intermediate_lens, projector_lens_1, projector_lens_2)` excitation vectors in `[0.2, 1.8]^4`, screened purely from public `NOMINAL_GEOMETRY` physics to keep predicted spot/grating radii `>= 2 px` inside the field of view, paired with alternating `x/y` upper/lower image deflector drives (`|u| <= 10`, with deflection included in predicted FOV screening) and balanced HT offset strata `{-20, 0, +20} V`. `L1` upstream lenses (`c1_lens`..`objective_lens`) and upstream deflectors stay at nominal settings to hold beam current constant.
- **4-frame block protocol (`reset_commands` between blocks):**
  1. Specimen retracted (`inserted=False`), undriven deflectors.
  2. Specimen retracted or inserted per frozen pool rule, `image_deflector_upper` driven only.
  3. `image_deflector_lower` driven only.
  4. Specimen inserted (`inserted=True`), undriven deflectors.
- **Shared start & randomization:** Both fixed and adaptive arms execute the same 4 spread-out warm-up blocks (`16` acquisitions), randomize arm execution order per seed, allocate fresh cold tmpfs `NUMBA_CACHE_DIR` per arm/seed, and share identical initialization, masks, shared-reference whitening covariance, Gauss–Newton step limits, and final from-scratch refit + step-halving Hessian pass.

### 3.2 All 7 Candidate Arms (3 Families + Hybrid ML)
1. **`nominal_design`** *(family: `no_iteration`, baseline context)* — submits `NOMINAL_GEOMETRY` + `1σ` prior scales with `0` acquisitions.
2. **`linear_one_step`** *(family: `no_iteration`, `B-5` simple baseline)* — single linearized Gauss–Newton step from nominal Jacobian `J_0` on the shared fixed-sweep observations.
3. **`gauss_newton_fixed_sweep`** *(family: `fixed_probes`, primary `B-5` pure-physics comparator)* — runs all 24 remaining predetermined sweep blocks in fixed pool order and solves regularized Gauss–Newton (`H = I + J^T J`) with shared-reference camera whitening.
4. **`gauss_newton_static_fisher_order`** *(family: `fixed_probes`, feedback-isolation control)* — pre-orders the 24 remaining blocks offline before acquiring any frame using `NOMINAL_GEOMETRY` axial Fisher information (isolates static design quality from online feedback).
5. **`gauss_newton_active_d_optimal`** *(family: `active_probes`)* — updates the current public-physics fit after each 4-frame block (`H = I + J^T J`, Schur complement `S = H_zz - H_zq H_qq^-1 H_qz` over axial `z_mm` parameters vs nuisance widths/gains/rotations) and picks the candidate block in the current HT stratum maximizing `Δ log det S` (tie-break max `λ_min(S)`, then pool index). Explicitly targets lifting `(image_deflector_upper @ 950.4 mm, diffraction_lens @ 1061.3 mm)` z/gain collinearity.
6. **`gauss_newton_active_a_optimal`** *(family: `active_probes`, Valency literature arm `arXiv:2601.20561`)* — identical active block-by-block loop minimizing posterior axial trace `tr(S^-1)` (or maximizing `Δ(-tr(S^-1))`).
7. **`hybrid_gn_ml_residual`** *(family: `hybrid_ml`, `DEC-39` physics + ML ablation)* — runs strictly inside `POLICY_ALLOWED_PACKAGES` (`numpy`/`scipy` only; e.g., regularized feature regression / Ridge-MLP warm-start and heteroscedastic moment-covariance predictor trained strictly on nominal-prior surrogate trajectories and/or inner cross-validation folds within `design_dev` `10–19`, never touching `20–29` or `30–49`). Must be evaluated head-to-head against pure-physics `gauss_newton_fixed_sweep` and active pure-physics GN at the exact same `112`-image budget (`B-5`).

---

## 4. Metrics, Calibration Lock, Controls & Gates

### 4.1 Metrics
- **Primary metric:** paired per-column reduction in axial position MAE (`|z_hat - z_true|` averaged across the `6` `L1` elements, in mm). Uncertainty uses whole-column paired resampling (`n = 10` columns in `design_dev`), never treating individual parameters as independent.
- **Secondary metrics:** EDMORE `score_column_estimates` (`total = 0.6 mean(A) + 0.4 mean(I)`, reported separately alongside raw/calibrated `accuracy` and `interval`), field-width/gain/deflector-gain/rotation MAE, empirical `±2σ` marginal coverage, mean `4s` interval width, uninflated prior-regularized SD ratio labels (`<0.10` well, `[0.10, 0.50)` coarse, `>=0.50` not — kept distinct from calibrated `s_cal`), per-element profile for `(image_deflector_upper, diffraction_lens)`, electron dose, low-count (`<100`) frame fraction, and split worker/policy timings (`compile_s`, `acquire_s`, `design_s`, `solve_s`, `wall_s`, `cpu_s`).

### 4.2 Gates & Controls
- **Gate M1 (single-column timing gate, seed `10` only):** Run `gauss_newton_fixed_sweep` first on `L1` seed `10` with cold tmpfs cache to measure true `compile_s`, `acquire_s`, `solve_s`, and `wall_s`. Verify projected 5-pair batch wall time fits within a **`60 min`** cap before opening `11–19`.
- **Gate H3 (5-pair initial filter, `L1` seeds `10–14`):** All `5` pairs complete at `112` images/arm, zero unlogged frames, no omitted failures, paired diagnostic plot, and zero isolation leaks. Continue active-design pitch if: mean axial MAE drops `>= 15%` relative to `gauss_newton_fixed_sweep`, `>= 4/5` pair wins, mean `total` rises by `>= 0.02`, mean `interval` and raw coverage do not drop, and `(image_deflector_upper, diffraction_lens)` projected sensitivity increases. **Bias safeguard:** a `>= 4/5` win rate happens `19%` (`6/32`) of the time under a symmetric null; therefore **Gate H3 is a screening filter only**, and **all `10` `design_dev` pairs (`10–19`)** must be completed and reported before making any claim or proceeding to `calibration_dev`.
- **Same-method arm-order invariance control (`same_method_arm_order_invariance`, `blocks: true`):** Because upstream `ColumnOracle.acquire` uses deterministic per-`(seed, acquisitions)` RNG with no policy-exposed seed override, run the identical deterministic `gauss_newton_fixed_sweep` policy on both arms in reversed execution order (`arm A first` vs `arm B first`, independent subprocesses and fresh cold tmpfs caches) across `10` paired `design_dev` columns (`10–19`). Both runs must agree bit-for-bit on estimates and produce exact zero paired axial MAE differences (`false_alarm = 0.0 <= 0.05`, `power = 1.0` against cross-arm state, cache, or ordering leakage); any non-zero difference blocks downstream claims until isolation symmetry is restored.
- **Calibration lock (`L1 calibration_dev`, seeds `20–29`):** After freezing solver hyperparameters, masks, and covariance estimators on `10–19`, open `20–29` once per arm. Compute `r_i = |estimate - truth| / (2 s_raw)` from uncapped positive prior-regularized Laplace `s_raw > 0`, set `c = max(1, nearest-rank 95th percentile of r_i)` weighted equally per column, report `s_cal = c * s_raw` without capping plus leave-one-column-out sensitivity and worst-column coverage, and lock `c` before opening `internal_holdback` (`30–49`). Any non-positive `s_raw` or missing/non-finite parameter from a failed fit is counted explicitly in convergence failures and assigned `r_i = +inf` (never silently dropped).
- **Stress cell S1 (`quarter_exposure_stress`, `blocks: false`):** Run once post-freeze on `L1 design_dev` (`seeds 10–19`, `n = 10` columns) at `exposure_s = 0.0025` (`112` images per arm) with identical solver rules; expected result stated in advance is wider intervals and possible vanishing of active gain under shot noise. Report wins, losses, and failures verbatim.

---

## 5. Study Card Preflight Verification (`g_preflight.py`)

- **Study card path:** `bench/study_card_2_4.json` (`schema: 1`, `data_class: "public"`)
- **Study card SHA-256:** `cabb39b6eeb809f6fe04df1aa848e09ee693ce7e8aa4f6a18af8c8c4627354b4`
- **Command:** `python scripts/g_preflight.py check bench/study_card_2_4.json`
- **Exit code & status:** `0` (`"status": "pass"`, `"failures": []`; P-6 reachability `exact: true` across `grid`, `coverage_adaptive` over all `6` sequences, and `fixed_order`, with `not_guaranteed: []` and `never: []`).
- **Recorded receipt & manifests (git-ignored):** `runs/column_2_4/preflight_receipt.json`

### Required `must_report` lines from `g_preflight.py`:
1. `[P-4] reference EDMORE column_oracle scorer and nominal geometry parity at commit 82263a15 (zero-acquisition check; real-column transfer unvalidated): internal_parity_only; gains are against an unvalidated reference`
2. `[P-7] control quarter_exposure_stress is reported only and does not block`

---

## Amendment 3 — 2026-12-16 JST — Organiser `T-23` Clarification Alignment

**Pre-freeze requirement (`B-2`).** Commit this amendment before opening `L1 calibration_dev` (`20–29`), `internal_holdback` (`30–49`) or any `L2`/`L3` seed. It applies prospectively to the submission and fresh evaluations. Preserve all earlier scores, labels and runtime pins (`B-3`). The rules source is Christoph Koch’s Challenge 2.4 Slack reply (2026-12-16 01:57 JST) and `MLM3_Challenges` commit `a0e4aeb`. EDMORE PR #11 was pending merge at clarification.

### 6.1 Reported uncertainty and identifiability (updates §4.1)

> Keep your reported σ consistent with your labels: the interval score already penalises σ that are smaller than your real error.
> — Christoph Koch

For every submitted parameter, report `sigma = sigma_cal = c * s_raw` (the uncapped `s_cal` of §4.2). Derive `identifiability` from that same reported posterior ratio `r = sigma_cal / prior_sigma`. Use `well` for `r < 0.10`, `coarse` for `0.10 <= r < 0.50` and `not` for `r >= 0.50`. This supersedes any uninflated submission-label instruction, including the L3 design audit.

Keep `s_raw / prior_sigma` solely as an internal diagnostic. In the write-up and dashboard, compare the diagnostic and calibrated ratios with the organisers’ idealised Cramér–Rao bound (CRB). The jury evaluates the explanation of discrepancies, including the effects of the realised probes, noise assumptions and calibration.

### 6.2 Independent level gates (updates §2 and preserves §4.2)

Teams may enter one, two or all three levels. Organisers score each level separately on three secret seeds.

- **`L1` Gate H3 remains failed (`B-3`).** Phase 0 `active_a_optimal` vs `fixed_sweep` on `design_dev 10–14` (`n = 5` pairs, `112` images/arm) gained **`+0.0197 < +0.0200`** in mean total score. The frozen threshold and all other §4.2 requirements stand. See `bench/results/2026-12-15-column-2-4-phase0/NOTES.md` (commands and recorded commit `40178ee`). No rescoring.
- **`L2` and `L3` unlock independently (`B-2`).** Replace the cross-level prerequisites in §2. Each level must first pass its own nominal forward-model parity and CRB identifiability checks using zero challenge seeds. Verify transport for `L2` (33 parameters) and include timing and hysteresis for `L3` (52 parameters). Neither level depends on `L1` H3.
- Use only the fresh splits registered in §2, in `design_dev` / `calibration_dev` / `internal_holdback` order. For `L2` these are `110–119` / `120–129` / `130–149`, and for `L3` they are `210–219` / `220–229` / `230–249`. Freeze each level’s design, solver and criteria before calibration. Use calibration only to fit and lock `c`, then evaluate holdback once per frozen arm. §1 isolation and practice seed restrictions remain in force.

### 6.3 Official runner, acquisition cost and exposure (updates §3.1)

The organisers run the headless HTTP `ColumnClient` without a GUI. The official invocation template is

```text
python solve.py --level <L1|L2|L3> --seed <secret> --url http://127.0.0.1:8790 --out <level>_<secret>.json --team "<name>"
```

Use `--local` for practice only. The wall-clock limit is **1.5 h (5400 s) per seed** from the first call. Write a valid nominal fallback JSON to `--out` immediately at startup. Monitor `col.time_left()` and atomically replace the file with the best valid submission before time expires.

The official budget is **3000.0 full acquisitions per seed**. Charge each image `max(1, floor(exposure_s / 5.0 + 1e-9)) / sqrt(binning)`. Fewer full acquisitions used wins a tie. Track fractional cost separately from the matched `112`-image comparisons in §3.1.

The organisers encourage hybrid physics, ML and active probing with variable exposure and binning. Before freeze, `design_dev` may test longer exposures (e.g. `1.0–5.0 s`) within `exposure_s <= 5.0`. Never exploit the floor above 5 s. Retain the `0.01 s` baseline and the original §4.2 low-dose S1 stress test at `0.0025 s` (quarter baseline), regardless of the selected exposure.

## Amendment 4 — 2026-12-16 JST — Pre-Holdback L1 Deployment Arm Selection (Committed Before `internal_holdback 30–49` Unblinds)

**Timing and blindness (B-1, B-2).** At approximately 06:00 JST the coordinator reported the run in progress at 43/80 episodes and zero holdback scores inspected by any agent or human. This amendment is for commit during execution, before unblinding. The commit timestamp records the freeze time. The only selection evidence is `bench/results/2026-12-16-column-2-4-l1-calibration/calibration_c_receipt.json` (SHA-256 `31d3127021802ce46a8e60a1ee5e41a0cd6ed7a42936fe5c89e51fce2477433a`, commit `ab861aa`, policy SHA-256 `08ea919ba0ad0a9401add6d3580fd8c8ca379a6a4475047c82ad1b25b841594f`).

**Change from §§2 and 6.2 (R-5).** The pre-calibration record `freeze_record_l1_ab861aa.json` named `gauss_newton_active_a_optimal` as default. After seeing `calibration_dev` 20–29, we expand its use beyond fitting c to choosing the L1 deployment arm among the four frozen arms. This decision is post hoc on calibration and pre-unblinding on holdback. It changes no solver, score, H3 criterion or prior result.

Choose the highest `mean_calibrated_total` on these ten calibration columns per arm, breaking ties by the narrower leave-one-column-out c range. Deploy `gauss_newton_static_fisher_order` by default in `solve.py`.

| Frozen L1 arm | Mean calibrated total | Locked c | Leave-one-column-out c range | Mean calibrated counts (well / coarse / not) | Deployment |
| --- | ---: | ---: | --- | --- | --- |
| `nominal_design` | 0.432080 | 1.0 | [1.0000, 1.0000] | 0.0 / 0.0 / 18.0 | Baseline |
| `gauss_newton_fixed_sweep` | 0.885699 | 3.043584312930332 | [1.3984, 3.9533] | 11.8 / 3.3 / 2.9 | Pre-named fallback |
| `gauss_newton_static_fisher_order` | 0.898942 | 3.3190313754546352 | [2.3197, 3.3398] | 12.1 / 4.3 / 1.6 | **Selected default** |
| `gauss_newton_active_a_optimal` | 0.784744 | 23.835915690503903 | [3.7108, 25.3622] | 0.8 / 10.8 / 6.4 | Original default |

The active A-optimal fit on seed 29 completed without convergence. Its apparent basin trap remains in the analysis. The arm's full-sample c was 23.8359 and its leave-one-out c excluding that column was 3.7108. This sensitivity does not establish the cause of the failure. Never drop seed 29.

**Confirmation and fallback (B-2, B-3, R-5).** Use `internal_holdback` 30–49 for confirmation only. Report all four arms verbatim with the exact locked c values above, including every failure. Never refit c on these columns or rerun 30–49.

Switch to `gauss_newton_fixed_sweep` (c = 3.043584312930332) only if static Fisher order has `mean_calibrated_total < 0.75` or at least 2 of 20 holdback columns with calibrated `total < 0.50`. If triggered, mark the holdback score **selection-contaminated** and validate the fallback only on fresh unseen seeds, including the organisers’ three secret seeds.

---

## Amendment 5 — 2026-12-16 JST — Pre-Calibration L2 Freeze & Pre-Registered Arm Selection

**Pre-freeze requirement (`B-1`, `B-2`).** Commit this amendment before opening any `L2 calibration_dev` (`120–129`) or `L2 internal_holdback` (`130–149`) seed. All earlier L1 and dev results stay untouched (`B-3`). This freeze covers `L2` (`33` parameters) under Amendment 3 §6.2 independent level gating (`design_dev 110–119` -> `calibration_dev 120–129` -> `internal_holdback 130–149`).

### Frozen `L2` Configuration (`A-015` Unanimous Dual-Family Approval)

- **Review verdict:** Both `GPT 6.3 Astra` and `Claude Fable 5.2` returned `L2_FREEZE_VERDICT: APPROVE_FOR_L2_CALIBRATION` on commit `0aa9029e70c363c378847c3c97c247bc13da5009` (`A014-MF1` + `A014-MF2` closed).
- **Policy & runner pins:** Freeze `src/mic_agent/policies/column_l2_rk4.py` at exact SHA-256 `839a86656783e200607064aa43c217f25fbe53d75add71c9e4352ee5cb31cb7e` (`level = "L2"`, `33` parameters). Frozen L1 policy `src/mic_agent/policies/column_inversion.py` remains untouched at SHA-256 `08ea919ba0ad0a9401add6d3580fd8c8ca379a6a4475047c82ad1b25b841594f`.
- **Budget & exposure pin:** `max_acquisitions = 140` images per column (`binning = 8`, `exposure_s = 0.01 s`), corresponding to `49.50` weighted full acquisitions (`1.65%` of the `3,000` budget); `nominal_design` takes `0` acquisitions.
- **`L2 design_dev (110–119)` frozen benchmark (`bench/results/2026-12-16-column-2-4-l2-freeze/`):**
  - `nominal_design`: mean total `0.4172` (median `0.4226`, axial MAE `1.5431 mm`)
  - `l2_rk4_fixed_sweep` (`B-5` baseline): mean total `0.8585` (median `0.8819`, axial MAE `0.8811 mm`)
  - `l2_rk4_static_fisher`: mean total `0.8760` (median `0.9012`, axial MAE `0.7830 mm`, `7/10` axial wins)
  - Bitwise equivalence: `0/30` score, per-parameter error, raw sigma, or chi-square differences vs archived `883d714` / `882904e` (`bench/results/2026-12-16-column-2-4-l2-design-dev/`), and `10/10` `same_method_arm_order_invariance` passed with `0.0` paired diff.
- **L2 Gate H3 & Seed `117` disclosure (`B-3`, `R-5`):** Paired `l2_rk4_static_fisher` vs `l2_rk4_fixed_sweep` on `110–119` does not clear Gate H3 (`mean ΔTotal = +0.0175 < +0.0200`, `95% CI [-0.0197, +0.0549]`; `sensitivity_not_increased` on `110–114` where `mean_total_gain = +0.0355` and `4/5` axial wins). Preserved cleanly per `B-3`, proceeding under Amendment 3 §6.2. Seed `117` (`total = 0.6204`, axial MAE `3.6981 mm` vs nominal `1.5869 mm`, `33.3%` coverage, `chi2/v = 7.33`, `severe_floor_applied = False`, `mini_condenser.z_mm` and `diffraction_lens.z_mm` at `±X_CLIP = ±5.0 mm`) is retained and disclosed without tuning (`A-015`).

### Pre-Registered L2 Calibration & Deployment Selection Rule

- **No post-hoc tuning (`B-1`, `B-2`):** `L2 calibration_dev (120–129)` fits global scalar `c` per arm ONLY (nearest-rank 95th percentile of `|err| / (2 * s_raw)`, floored at `1.0`, over `330` parameters/arm). Zero policy or solver edits occur between `calibration_dev (120–129)` and `internal_holdback (130–149)`.
- **Pre-registered deployment arm & sole fallback:** `l2_rk4_static_fisher` is pre-registered as the primary L2 deployment arm. `l2_rk4_fixed_sweep` is pre-designated as the sole deterministic fallback ONLY IF on `L2 calibration_dev (120–129)` `l2_rk4_static_fisher` fails to produce a valid finite calibration multiplier `c_L2` (`n_inf_r_i > 0` or `lockable != True` / invalid receipt) OR scores strictly lower than `l2_rk4_fixed_sweep` on `mean_calibrated_total`.
- **Single-shot holdback reporting (`130–149`):** All three frozen L2 arms (`nominal_design`, `l2_rk4_fixed_sweep`, `l2_rk4_static_fisher`) are evaluated once on `L2 internal_holdback (130–149)` and reported verbatim with their locked `c` values, calibrated scores, calibrated `±2σ` coverage (mean and min), raw diagnostics, and Amendment 3 §6.1 calibrated vs raw identifiability counts.
