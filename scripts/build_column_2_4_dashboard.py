#!/usr/bin/env python3
"""Challenge 2.4 diagnostic reviewer dashboard: one self-contained HTML page from a column ``results.json``.

    python scripts/build_column_2_4_dashboard.py --results runs/.../results.json \
        [--submission sub_l1.json ...] [--out dashboard.html] [--title "..."] [--atlas-arm gauss_newton_fixed_sweep]

The page has five panels:

1. Header and mandatory disclosures (B-8 digital-twin banner, P-4 / P-7 ``must_report`` lines, level, split, n, SHAs).
2. Paired arm comparison table and score / axial-MAE SVG charts (B-5), with acquisitions against the 3,000 cap.
3. Per-element axial ``z_mm`` calibration atlas: error against the +/-2 sigma interval per seed, the dominant
   (collective axial) error eigenmode, and automatic flags for high-leverage outliers
   (``|err| > 2 sigma`` or ``chi2_block / dof > 3``).
4. Cramer-Rao identifiability matrix (well / coarse / not) against the organisers' camera-only CRB reference
   (L1 18/0/0, L2 31/2/0, L3 37/10/5).
5. Reliability and governance audit strip (invariance control, P-2 identity scan, /dev/shm, frames, caveats).

Standard library only. Pure HTML + CSS + inline SVG; a few lines of vanilla JS only add a seed filter, and the page
reads fully with JS disabled. No external URL, font or asset is referenced. Every interpolated string goes through
``esc`` (host-path scrubbing, then ``html.escape``), and the finished page is checked once more for host paths.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

# ================================================================ constants
BUDGET_CAP = 3000                       # full acquisitions per column
# Older reports omitted binning. At ab861aa every acquire in column_inversion.py
# uses DEFAULT_BINNING = 8. Only infer it for that exact policy file.
BIN8_POLICY_SHA256 = '08ea919ba0ad0a9401add6d3580fd8c8ca379a6a4475047c82ad1b25b841594f'
OUTLIER_SIGMA_K = 2.0                   # |err| > k * sigma flags a calibration outlier
OUTLIER_CHI2_DOF = 3.0                  # chi2_block / dof (or run chi2/valid) above this flags a misfit
ARM_ORDER = ('nominal_design', 'linear_one_step', 'gauss_newton_fixed_sweep', 'gauss_newton_static_fisher_order',
             'gauss_newton_active_d_optimal', 'gauss_newton_active_a_optimal', 'hybrid_gn_ml_residual')
ARM_ALIASES = {'static_fisher': 'gauss_newton_static_fisher_order', 'active_d': 'gauss_newton_active_d_optimal',
               'active_a': 'gauss_newton_active_a_optimal', 'fixed_sweep': 'gauss_newton_fixed_sweep',
               'hybrid': 'hybrid_gn_ml_residual', 'nominal': 'nominal_design', 'linear': 'linear_one_step'}
ARM_LABEL = {'nominal_design': 'nominal_design', 'linear_one_step': 'linear_one_step',
             'gauss_newton_fixed_sweep': 'gauss_newton_fixed_sweep',
             'gauss_newton_static_fisher_order': 'static_fisher', 'gauss_newton_active_d_optimal': 'active_d',
             'gauss_newton_active_a_optimal': 'active_a', 'hybrid_gn_ml_residual': 'hybrid_gn_ml_residual'}
ARM_ROLE = {'nominal_design': 'no-iteration context', 'linear_one_step': 'B-5 simple baseline',
            'gauss_newton_fixed_sweep': 'B-5 pure-physics comparator', 'gauss_newton_static_fisher_order':
            'feedback-isolation control', 'gauss_newton_active_d_optimal': 'active D-optimal',
            'gauss_newton_active_a_optimal': 'active A-optimal', 'hybrid_gn_ml_residual': 'physics + ML hybrid'}
ARM_COLOR = {'nominal_design': '#9aa1ab', 'linear_one_step': '#b07aa1', 'gauss_newton_fixed_sweep': '#2f6fb0',
             'gauss_newton_static_fisher_order': '#59a14f', 'gauss_newton_active_d_optimal': '#e07b29',
             'gauss_newton_active_a_optimal': '#c4512e', 'hybrid_gn_ml_residual': '#6b5bb5'}
DEFAULT_DISCLOSURE = (
    'Digital-twin disclosure (B-8): Every column image, transfer map, and hidden truth value comes from the pinned '
    'upstream EDMORE / emtwin ColumnOracle simulator; no physical Titan 300 or JEOL hardware transfer is claimed or '
    'measured.')
REQUIRED_MUST_REPORT = (
    '[P-4] reference EDMORE column_oracle scorer and nominal geometry parity at commit 82263a15 (zero-acquisition '
    'check; real-column transfer unvalidated): internal_parity_only; gains are against an unvalidated reference',
    '[P-7] control quarter_exposure_stress is reported only and does not block',
)
LABELS = ('well', 'coarse', 'not')
LABEL_RANK = {'well': 2, 'coarse': 1, 'not': 0}
# Organisers' camera-only CRB reference (SPEC-2.4 §1.3 and §2.5): counts and the non-`well` verdicts with SD ratio.
CRB_REFERENCE = {
    'L1': {'counts': {'well': 18, 'coarse': 0, 'not': 0}, 'n': 18, 'non_well': {}},
    'L2': {'counts': {'well': 31, 'coarse': 2, 'not': 0}, 'n': 33,
           'non_well': {'beam_deflector_upper.z_mm': ('coarse', 0.194),
                        'beam_deflector_lower.z_mm': ('coarse', 0.108)}},
    'L3': {'counts': {'well': 37, 'coarse': 10, 'not': 5}, 'n': 52,
           'non_well': {'c2_lens.z_mm': ('not', 0.869), 'c2_lens.gain': ('not', 0.778),
                        'c1_lens.z_mm': ('not', 0.643), 'gun_deflector.z_mm': ('not', 0.583),
                        'c2_aperture.z_mm': ('not', 0.582), 'c1_lens.hysteresis': ('coarse', 0.486),
                        'c2_lens.half_width_mm': ('coarse', 0.483), 'gun_deflector.rotation_deg': ('coarse', 0.372),
                        'c1_lens.gain': ('coarse', 0.299), 'c3_lens.z_mm': ('coarse', 0.279),
                        'beam_deflector_upper.z_mm': ('coarse', 0.228), 'c2_lens.hysteresis': ('coarse', 0.212),
                        'c1_lens.half_width_mm': ('coarse', 0.164), 'c3_lens.hysteresis': ('coarse', 0.145),
                        'beam_deflector_lower.z_mm': ('coarse', 0.122)}},
}
SPOTLIGHT_ELEMENTS = ('c1_lens', 'c2_lens', 'c2_aperture', 'gun_deflector')
LEVEL_ORDER = ('L1', 'L2', 'L3')
MAGNITUDE_MODE_TITLE = '|error| magnitude profile — directional collective mode unavailable without signed errors'
# Registered practice seed blocks (bench/COLUMN_2_4_PROTOCOL.md §2), used only to label a submission's split.
SEED_BLOCKS = {
    'L1': ((0, 9, 'burned_or_quarantined'), (10, 19, 'design_dev'), (20, 29, 'calibration_dev'),
           (30, 49, 'internal_holdback')),
    'L2': ((110, 119, 'design_dev'), (120, 129, 'calibration_dev'), (130, 149, 'internal_holdback')),
    'L3': ((210, 219, 'design_dev'), (220, 229, 'calibration_dev'), (230, 249, 'internal_holdback')),
}
SPLIT_DESCRIPTIONS = {
    'design_dev': 'development split: design and solver selection, ablations; not a held-out result',
    'calibration_dev': 'calibration split: used only to fit the uncertainty multiplier c; not a held-out result',
    'internal_holdback': 'sealed internal holdback, evaluated once per frozen arm (held-out practice result)',
}

# ================================================================ scrubbing and escaping
_PATH_TAIL = r"[^\s\"'<>`]*"
# Sensitive roots match anywhere in a string, also when embedded ("log:/mnt/share", "uri=x/Users/...", inside a URL,
# "prefix/tmp/example/log", "prefix/dev/shm/example"); the temp roots need their trailing slash so that the bare
# concept "/dev/shm" stays readable. Generic roots match only at a token start (not after a word character or '.').
_SENSITIVE_ROOTS = r'home|mnt|Users|root|media|Volumes|private|scratch|gpfs|lustre|nfs|srv'
_EMBEDDED_TEMP_ROOTS = r'tmp|var|dev/shm|run/user'
_GENERIC_ROOTS = r'run|opt|data|net|work|workspace'
_HOST_PATH = re.compile(
    r"/(?:" + _SENSITIVE_ROOTS + r")(?![\w-])" + _PATH_TAIL +
    r"|/(?:" + _EMBEDDED_TEMP_ROOTS + r")/" + _PATH_TAIL +
    r"|(?<![\w.])/(?:" + _GENERIC_ROOTS + r")/" + _PATH_TAIL +
    r"|~/" + _PATH_TAIL +
    r"|file:/{2,3}" + _PATH_TAIL +
    r"|(?<![A-Za-z])[A-Za-z]:\\" + _PATH_TAIL)
PATH_PLACEHOLDER = '[host path removed]'
FIELD_PLACEHOLDER = '[redacted field]'
# Fallback rules, a byte-for-byte copy of src/mic_agent/public_export.py (PRIVATE, SECRETS, EMAIL, _EMAIL_OK) for a
# checkout without that module; tests assert the patterns are identical. Literals are split so that this source file
# never matches the audit itself.
_FALLBACK_PRIVATE = re.compile(
    r'/mnt/' r'Public|nex' r'itia|ubu' r'ntu2|Bone' r'Cell|colab-' r'scheduler|gco-' r'gateway|credentials\.' r'env|'
    r'hei' r'yu|LC' r'MD|/home/' r'[a-z]|192\.' r'168\.'
    r'|oka' r'yama(?!\s+university\b(?!\s+(?:server|endpoint|llm|api|qwen|backend|host|cluster)))', re.I)
_FALLBACK_KEY_VARS = r'(?:VALENCY_MCP_API|ANTHROPIC_API_KEY|MIC_LIT_MCP_TOKEN|OPENAI_API_KEY|[A-Z0-9_]*_API_KEY)'
_FALLBACK_SECRETS = (
    ('anthropic_key', re.compile(r'sk-' r'ant-', re.I)),
    ('openai_style_key', re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}')),
    ('bearer_token', re.compile(r'\bbearer\s+[A-Za-z0-9._~+/-]{16,}', re.I)),
    ('key_assignment', re.compile(_FALLBACK_KEY_VARS + r'''["']?\s*[:=]\s*["']?[^\s"'{}$<]''')),
    ('private_key_block', re.compile(r'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE' r' KEY-----')),
    ('github_token', re.compile(r'\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}')),
    ('aws_access_key', re.compile(r'\bAKIA[0-9A-Z]{16}\b')),
    ('huggingface_token', re.compile(r'(?<![A-Za-z0-9])hf_(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])[A-Za-z0-9]{34,}')),
    ('slack_token', re.compile(r'\bxox[abpors]-[A-Za-z0-9-]{10,}')),
)
_FALLBACK_EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b')
_FALLBACK_EMAIL_OK = re.compile(r'^(?:noreply@.*|.*@users\.noreply\.github\.com|.*\.invalid|'
                                r'.*@example\.(?:com|org|net))$', re.I)


def _repo_rules():
    """The repo's own public_export audit regexes when importable (same rules as the export audit), else None."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
        from mic_agent import public_export as pe  # noqa: PLC0415  (optional, stdlib-only module)
        return pe
    except ImportError:  # pragma: no cover - public repo without the export module
        return None
    finally:
        if sys.path and sys.path[0].endswith('src'):
            sys.path.pop(0)


_PE = _repo_rules()


def _rules():
    """(PRIVATE, SECRETS, EMAIL, EMAIL_OK): the repo's export-audit rules, else the identical fallback copy."""
    if _PE is not None:
        return _PE.PRIVATE, _PE.SECRETS, _PE.EMAIL, _PE._EMAIL_OK
    return _FALLBACK_PRIVATE, _FALLBACK_SECRETS, _FALLBACK_EMAIL, _FALLBACK_EMAIL_OK


def suspect_reason(text: str) -> str | None:
    """Why a string must not be published (secret, private name, personal e-mail), or None."""
    private, secrets, email, email_ok = _rules()
    for name, rx in secrets:
        if rx.search(text):
            return name
    if private.search(text):
        return 'private_name'
    if any(not email_ok.match(m.group(0)) for m in email.finditer(text)):
        return 'email'
    return None


def scrub_text(value) -> str:
    """Host paths become ``[host path removed]``; then a field that still holds a secret, a private name or a
    personal e-mail address is replaced WHOLE by ``[redacted field]`` (never just the matched prefix)."""
    s = '' if value is None else str(value)
    s = _HOST_PATH.sub(PATH_PLACEHOLDER, s)
    return FIELD_PLACEHOLDER if suspect_reason(s) else s


def esc(value) -> str:
    """Scrub, then HTML-escape (quotes included): the only way a data string enters the page."""
    return html.escape(scrub_text(value), quote=True)


def as_count(value) -> int | None:
    """A strict non-negative, non-bool ``int`` count, or None (strings such as ``"<script>"`` or ``"10"`` refused)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def num(value) -> float | None:
    """A finite float, or None for None / NaN / inf / bool / non-numbers."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = float(value)
    return v if math.isfinite(v) else None


def fmt(value, nd: int = 3, pct: bool = False) -> str:
    v = num(value)
    if v is None:
        return '&mdash;'
    return f'{100 * v:.1f}%' if pct else f'{v:.{nd}f}'


def fmt_pct_value(value, nd: int = 1) -> str:
    """A value already in percent (e.g. ``rel_axial_mae_reduction_pct``)."""
    v = num(value)
    return '&mdash;' if v is None else f'{v:.{nd}f}%'


_HEX_SHA = re.compile(r'[0-9a-fA-F]{7,64}')


def short_sha(value, n: int = 12) -> str:
    """A shortened commit / SHA-256. The FULL original string is checked first (secret, private name, e-mail, host
    path): a suspect value is redacted whole, never truncated into view; a clean value that is not a 7-64 digit hex
    SHA is reported as invalid rather than shown."""
    if value is None or value == '':
        return '&mdash;'
    s = str(value)
    if suspect_reason(s) or _HOST_PATH.search(s):
        return esc(FIELD_PLACEHOLDER)
    if not _HEX_SHA.fullmatch(s):
        return esc('[not a hex SHA]')
    return esc(s[:n])


def canon_arm(name) -> str:
    s = str(name)
    return ARM_ALIASES.get(s, s)


def arm_label(name) -> str:
    return ARM_LABEL.get(canon_arm(name), str(name))


def arm_color(name) -> str:
    return ARM_COLOR.get(canon_arm(name), '#5f6b7a')


def short_element(el: str) -> str:
    s = el.replace('_deflector', ' defl').replace('_lens', '').replace('_', ' ')
    s = s.replace('defl upper', 'defl up').replace('defl lower', 'defl lo').replace('projector', 'proj')
    return s[:16]


# ================================================================ data extraction
def load_json(path) -> dict:
    with open(path, encoding='utf-8') as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError('expected a JSON object')
    return data


def runs_of(results: dict) -> list[dict]:
    runs = results.get('runs')
    return [r for r in runs if isinstance(r, dict)] if isinstance(runs, list) else []


def is_completed(run: dict) -> bool:
    return run.get('status') == 'completed'


def arms_present(results: dict) -> list[str]:
    seen = []
    for a in list(as_dict(results.get('arm_aggregates')).keys()) + [r.get('arm') for r in runs_of(results)]:
        if a is not None and canon_arm(a) not in seen:
            seen.append(canon_arm(a))
    order = {a: i for i, a in enumerate(ARM_ORDER)}
    return sorted(seen, key=lambda a: (order.get(a, len(order)), a))


def _aggregate(results: dict, arm: str) -> dict:
    agg = as_dict(results.get('arm_aggregates'))
    for k, v in agg.items():
        if canon_arm(k) == arm and isinstance(v, dict):
            return v
    return {}


def _mean(values) -> float | None:
    vals = [v for v in (num(x) for x in values) if v is not None]
    return sum(vals) / len(vals) if vals else None


def _budget_stats(results: dict, agg: dict, runs: list[dict]) -> dict:
    """Convert each run before averaging, since exposure and binning may vary."""
    def nonnegative(value):
        v = num(value)
        return v if v is not None and v >= 0 else None

    frames, costs, bins = [], [], set()
    for run in runs or [agg]:
        report = as_dict(run.get('policy_report'))
        raw = nonnegative(run.get('acquisitions', run.get('mean_acquisitions')))
        charge = nonnegative(run.get('acquisitions_charged'))
        if raw is None and charge is None:
            continue
        policy = run.get('policy_sha256', results.get('policy_sha256'))
        default_bin = 8 if policy == BIN8_POLICY_SHA256 else None
        b = num(report.get('binning', results.get('binning', default_bin)))
        exposure = num(report.get('exposure_s', results.get('exposure_s')))
        if raw is not None:
            frames.append(raw)
            bins.add(b if b and b > 0 else None)
            if charge is None and b and b > 0 and exposure and exposure > 0:
                charge = num(raw * (max(1, math.floor(exposure / 5.0 + 1e-9)) / math.sqrt(b)))
        costs.append(charge)

    charged = nonnegative(agg.get('mean_acquisitions_charged', agg.get('acquisitions_charged')))
    if charged is None and None not in costs:
        charged = _mean(costs)
    return dict(acquisitions=_mean(frames), acquisitions_charged=charged,
                binning=next(iter(bins)) if len(bins) == 1 else None)


def arm_rows(results: dict) -> list[dict]:
    """One row per arm for the comparison table; falls back to recomputing from runs when aggregates are absent."""
    rows = []
    factors = {canon_arm(k): v for key in ('calibration_c_by_arm', 'calibration_c_applied_by_arm')
               for k, v in as_dict(results.get(key)).items()}
    for arm in arms_present(results):
        agg = _aggregate(results, arm)
        rs = [r for r in runs_of(results) if canon_arm(r.get('arm')) == arm]
        done = [r for r in rs if is_completed(r)]
        score = lambda r, k: as_dict(r.get('score')).get(k)          # noqa: E731
        metric = lambda r, k: as_dict(r.get('metrics')).get(k)       # noqa: E731
        covs = [num(metric(r, 'coverage_2sigma')) for r in done]
        covs = [c for c in covs if c is not None]
        count = lambda k, default: as_count(agg[k]) if k in agg else default   # noqa: E731
        row = dict(
            arm=arm, n_runs=count('n_runs', len(rs)), n_completed=count('n_completed', len(done)),
            n_converged=count('n_converged', None),
            total=agg.get('mean_total', _mean(score(r, 'total') for r in done)),
            accuracy=agg.get('mean_accuracy', _mean(score(r, 'accuracy') for r in done)),
            interval=agg.get('mean_interval', _mean(score(r, 'interval') for r in done)),
            axial=agg.get('mean_axial_z_mae_mm', _mean(metric(r, 'axial_z_mae_mm') for r in done)),
            coverage=agg.get('mean_coverage_2sigma', _mean(covs)),
            worst_coverage=agg.get('worst_column_coverage_2sigma', min(covs) if covs else None),
            chi2=agg.get('mean_chi2_per_valid',
                         _mean(as_dict(r.get('policy_report')).get('chi2_per_valid') for r in done)),
            **_budget_stats(results, agg, rs),
            seeds=sorted({r.get('seed') for r in rs if isinstance(r.get('seed'), int)}))
        row['ident'] = as_dict(agg.get('mean_raw_identifiability_counts'))
        if num(agg.get('mean_calibrated_total')) is not None:
            row['raw'] = {k: row[k] for k in ('total', 'accuracy', 'interval', 'coverage', 'worst_coverage', 'ident')}
            row.update(total=agg['mean_calibrated_total'], accuracy=agg.get('mean_calibrated_accuracy'),
                       interval=agg.get('mean_calibrated_interval'), coverage=agg.get('mean_calibrated_coverage_2sigma'),
                       worst_coverage=agg.get('worst_column_calibrated_coverage_2sigma'),
                       ident=as_dict(agg.get('mean_calibrated_identifiability_counts')),
                       calibration_c=num(agg.get('calibration_c', factors.get(arm))))
        rows.append(row)
    if any('raw' in r for r in rows):
        rows.sort(key=lambda r: (0, -r['total']) if 'raw' in r else (1, 0))
    return rows


def _param_entry_sigma(entry: dict) -> tuple[float | None, str]:
    for key in ('sigma_raw', 'sigma', 'sigma_cal', 's_raw'):
        v = num(entry.get(key))
        if v is not None and v > 0:
            return v, key
    return None, ''


def _param_entry_error(entry: dict) -> tuple[float | None, bool]:
    """(error, signed?) from a per-parameter entry: a signed error when one is recorded, else ``abs_error``."""
    for key in ('signed_error', 'error'):
        v = num(entry.get(key))
        if v is not None:
            return v, True
    v = num(entry.get('abs_error'))
    return (abs(v), False) if v is not None else (None, False)


def _chi2_dof(entry: dict) -> float | None:
    direct = num(entry.get('chi2_block_per_dof'))
    if direct is not None:
        return direct
    c, d = num(entry.get('chi2_block')), num(entry.get('dof'))
    return c / d if c is not None and d is not None and d > 0 else None


def default_atlas_arm(results: dict) -> str | None:
    arms = arms_present(results)
    if 'gauss_newton_fixed_sweep' in arms:
        return 'gauss_newton_fixed_sweep'
    rest = [a for a in arms if a != 'nominal_design']
    return rest[0] if rest else (arms[0] if arms else None)


def atlas_cells(results: dict, arm: str, param: str = 'z_mm') -> tuple[list[str], list[dict]]:
    """Elements (in recorded order) and one record per run of ``arm`` with per-element cells for ``param``."""
    elements, records = [], []
    for r in runs_of(results):
        if canon_arm(r.get('arm')) != arm:
            continue
        per = as_dict(as_dict(r.get('metrics')).get('per_parameter'))
        run_chi2 = num(as_dict(r.get('policy_report')).get('chi2_per_valid'))
        cells = {}
        for key, entry in per.items():
            if not isinstance(entry, dict) or '.' not in str(key):
                continue
            el, par = str(key).rsplit('.', 1)
            if par != param:
                continue
            if el not in elements:
                elements.append(el)
            err, signed = _param_entry_error(entry)
            sigma, sigma_key = _param_entry_sigma(entry)
            chi2_dof = _chi2_dof(entry)
            reasons = []
            if err is not None and sigma is not None and abs(err) > OUTLIER_SIGMA_K * sigma:
                reasons.append(f'|err| > {OUTLIER_SIGMA_K:g}σ')
            if chi2_dof is not None and chi2_dof > OUTLIER_CHI2_DOF:
                reasons.append(f'χ²_block/dof > {OUTLIER_CHI2_DOF:g}')
            cells[el] = dict(err=err, signed=signed, sigma=sigma, sigma_key=sigma_key, chi2_dof=chi2_dof,
                             ratio=(abs(err) / (OUTLIER_SIGMA_K * sigma)) if err is not None and sigma else None,
                             reasons=reasons)
        slot = r.get('slot_label')
        tag = f"{r.get('seed')}" + (f' · {slot}' if slot else '')
        records.append(dict(seed=r.get('seed'), slot=slot, tag=tag, status=r.get('status'), run_chi2=run_chi2,
                            run_flag=run_chi2 is not None and run_chi2 > OUTLIER_CHI2_DOF, cells=cells))
    records.sort(key=lambda d: (d['seed'] is None, d['seed'] if isinstance(d['seed'], int) else 0, str(d['slot'] or '')))
    return elements, records


def find_outliers(results: dict, arm: str | None = None, param: str = 'z_mm') -> list[dict]:
    """High-leverage caustic / calibration outliers: ``|err| > 2 sigma`` or ``chi2_block/dof > 3`` per element, and
    runs whose overall chi2 per valid observable exceeds 3."""
    arms = [canon_arm(arm)] if arm else [a for a in arms_present(results)]
    found = []
    for a in arms:
        _, records = atlas_cells(results, a, param)
        for rec in records:
            for el, c in rec['cells'].items():
                if c['reasons']:
                    found.append(dict(arm=a, seed=rec['seed'], slot=rec['slot'], element=el, param=param, err=c['err'],
                                      sigma=c['sigma'], chi2_dof=c['chi2_dof'], reasons=list(c['reasons'])))
            if rec['run_flag']:
                found.append(dict(arm=a, seed=rec['seed'], slot=rec['slot'], element='(whole run)', param='chi2_per_valid',
                                  err=None, sigma=None, chi2_dof=rec['run_chi2'],
                                  reasons=[f'run χ²/valid > {OUTLIER_CHI2_DOF:g}']))
    return found


def jacobi_eigh(a: list[list[float]], tol: float = 1e-14, max_sweeps: int = 100):
    """Eigen-decomposition of a real symmetric matrix by cyclic Jacobi rotations (deterministic, no start vector, so
    it cannot settle on a secondary eigenvector). Returns (eigenvalues, eigenvectors as columns of a k x k list)."""
    k = len(a)
    scale = max((abs(float(x)) for row in a for x in row), default=0.0)
    v = [[1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    if scale == 0.0 or not math.isfinite(scale):
        return [0.0] * k, v
    m = [[float(x) / scale for x in row] for row in a]      # scale-invariant: entries in [-1, 1]
    for _ in range(max_sweeps):
        off = sum(m[i][j] ** 2 for i in range(k) for j in range(k) if i != j)
        if off <= tol * sum(m[i][j] ** 2 for i in range(k) for j in range(k)):   # relative to ||A||_F^2
            break
        for p in range(k - 1):
            for q in range(p + 1, k):
                if m[p][q] == 0.0:
                    continue
                theta = (m[q][q] - m[p][p]) / (2.0 * m[p][q])
                t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for r in range(k):                       # A <- A J (columns p, q)
                    mrp, mrq = m[r][p], m[r][q]
                    m[r][p], m[r][q] = c * mrp - s * mrq, s * mrp + c * mrq
                for r in range(k):                       # A <- J^T A (rows p, q)
                    mpr, mqr = m[p][r], m[q][r]
                    m[p][r], m[q][r] = c * mpr - s * mqr, s * mpr + c * mqr
                for r in range(k):                       # V <- V J
                    vrp, vrq = v[r][p], v[r][q]
                    v[r][p], v[r][q] = c * vrp - s * vrq, s * vrp + c * vrq
    return [m[i][i] * scale for i in range(k)], v


def dominant_mode(elements: list[str], records: list[dict]) -> dict | None:
    """The leading error mode of the columns x elements error matrix E (complete rows only).

    * Signed errors on EVERY cell (homogeneous): leading eigenvector of E^T E by the Jacobi solver, its share of
      sum(err^2) and whether all loadings share one sign (a directional, collective axial stretch/shift).
    * Any unsigned (``abs_error``) cell: no directional claim and no variance share; returns the normalised mean
      |error| per element, ``kind='magnitude'``. Signed and absolute errors are never mixed in one matrix.
    """
    k = len(elements)
    cells_all = [rec['cells'].get(el) for rec in records for el in elements]
    present = [c for c in cells_all if c and c.get('err') is not None]
    rows = [[rec['cells'][el]['err'] for el in elements] for rec in records
            if all(el in rec['cells'] and rec['cells'][el].get('err') is not None for el in elements)]
    if len(rows) < 2 or k < 2:
        return None
    homogeneous = bool(present) and all(c.get('signed') is True for c in present)
    if not homogeneous:
        prof = [sum(abs(r[j]) for r in rows) / len(rows) for j in range(k)]
        top = max(prof)
        if top <= 0:
            return None
        return dict(kind='magnitude', profile=[x / top for x in prof], n_rows=len(rows), signed=False,
                    collective=None, explained=None)
    m = [[sum(r[i] * r[j] for r in rows) for j in range(k)] for i in range(k)]
    trace = sum(m[i][i] for i in range(k))
    if trace <= 0:
        return None
    vals, vecs = jacobi_eigh(m)
    lead = max(range(k), key=lambda i: (vals[i], -i))
    v = [vecs[r][lead] for r in range(k)]
    pivot = max(range(k), key=lambda i: (abs(v[i]), -i))     # deterministic sign: largest |loading| positive
    if v[pivot] < 0:
        v = [-x for x in v]
    same_sign = all(x >= -1e-9 for x in v) or all(x <= 1e-9 for x in v)
    return dict(kind='signed', loadings=v, explained=max(0.0, vals[lead]) / trace, n_rows=len(rows), signed=True,
                collective=same_sign)


def posterior_labels(results: dict, arm: str) -> dict[str, dict]:
    """Per-parameter majority posterior label over the arm's runs (``policy_report.ref_identifiability``, which the
    policy computes from its own uninflated prior-regularised SD ratios)."""
    tallies: dict[str, dict[str, int]] = {}
    for r in runs_of(results):
        if canon_arm(r.get('arm')) != arm:
            continue
        ident = as_dict(r.get('policy_report')).get('ref_identifiability') or {}
        for key, lbl in ident.items():
            if lbl in LABELS:
                tallies.setdefault(str(key), {l: 0 for l in LABELS})[lbl] += 1
    out = {}
    for key, t in tallies.items():
        total = sum(t.values())
        best = max(LABELS, key=lambda l: (t[l], LABEL_RANK[l] * -1))
        out[key] = dict(label=best, frac=t[best] / total if total else None, n=total)
    return out


def reference_label(level: str, key: str) -> tuple[str | None, float | None]:
    ref = CRB_REFERENCE.get(str(level))
    if ref is None:
        return None, None
    lbl, ratio = ref['non_well'].get(key, ('well', None))
    return lbl, ratio


def split_name(value) -> str:
    """The recorded split as text, or ``unrecorded``; never assumed to be a dev split."""
    return value if isinstance(value, str) and value.strip() else 'unrecorded'


def split_description(split) -> str:
    s = split_name(split)
    if s == 'unrecorded':
        return 'split not recorded in the file: development vs held-out status unknown'
    return SPLIT_DESCRIPTIONS.get(s, f'unregistered split "{s}": development vs held-out status unknown')


def level_name(value) -> str:
    return value if isinstance(value, str) and value.strip() else 'unrecorded'


def submission_split(sub: dict) -> str:
    """A submission's split: its own ``split`` field if present, else the registered seed block of its level."""
    if isinstance(sub.get('split'), str) and sub['split'].strip():
        return sub['split']
    seed, level = sub.get('seed'), sub.get('level')
    if isinstance(seed, int) and not isinstance(seed, bool):
        for lo, hi, name in (SEED_BLOCKS.get(level, ()) if isinstance(level, str) else ()):
            if lo <= seed <= hi:
                return name
        return 'unregistered_seed'
    return 'unrecorded'


def _level_key(level: str):
    return (LEVEL_ORDER.index(level) if level in LEVEL_ORDER else len(LEVEL_ORDER), level)


def group_submissions(submissions: list[dict]) -> dict[tuple[str, str], list[tuple[int, dict]]]:
    """Submissions grouped by (level, split), levels in L1/L2/L3 order; each entry keeps its 0-based input index."""
    groups: dict[tuple[str, str], list[tuple[int, dict]]] = {}
    for i, sub in enumerate(submissions):
        groups.setdefault((level_name(sub.get('level')), submission_split(sub)), []).append((i, sub))
    return dict(sorted(groups.items(), key=lambda kv: (_level_key(kv[0][0]), kv[0][1])))


def label_counts(labels) -> dict[str, int]:
    out = {l: 0 for l in LABELS}
    for lbl in labels:
        if lbl in out:
            out[lbl] += 1
    return out


def is_spotlight(key: str) -> bool:
    el, _, par = key.rpartition('.')
    return par == 'hysteresis' or el in SPOTLIGHT_ELEMENTS


# ================================================================ SVG helpers
def _svg_open(w: int, h: int, label: str) -> str:
    return (f'<svg class="chart" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{esc(label)}">')


def _ticks(lo: float, hi: float, n: int = 4) -> list[float]:
    if hi <= lo:
        return [lo]
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=raw)
    start = math.ceil(lo / step) * step
    out, t = [], start
    while t <= hi + 1e-12 and len(out) < 12:
        out.append(round(t, 12))
        t += step
    return out


def hbar_svg(items: list[tuple[str, float | None, str]], title: str, unit: str, nd: int = 3,
             lower_better: bool = False, ref: float | None = None) -> str:
    left, right, row_h, top = 170, 56, 24, 30
    w = 548
    h = top + row_h * max(1, len(items)) + 26
    vals = [num(v) for _, v, _ in items]
    vmax = max([v for v in vals if v is not None] + ([ref] if ref else []) + [1e-12])
    scale = (w - left - right) / vmax
    out = [_svg_open(w, h, title), f'<text x="0" y="16" class="ct">{esc(title)}</text>']
    for t in _ticks(0, vmax):
        x = left + t * scale
        out.append(f'<line x1="{x:.1f}" y1="{top - 4}" x2="{x:.1f}" y2="{h - 22}" class="grid"/>'
                   f'<text x="{x:.1f}" y="{h - 8}" class="tick" text-anchor="middle">{t:g}</text>')
    if ref is not None:
        x = left + ref * scale
        out.append(f'<line x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{h - 22}" class="refline"/>')
    for i, (label, _, color) in enumerate(items):
        y = top + i * row_h
        v = vals[i]
        out.append(f'<text x="{left - 8}" y="{y + 15}" class="lab" text-anchor="end">{esc(label)}</text>')
        if v is None:
            out.append(f'<text x="{left + 4}" y="{y + 15}" class="na">n/a</text>')
            continue
        bw = max(1.0, v * scale)
        out.append(f'<rect x="{left}" y="{y + 3}" width="{bw:.1f}" height="{row_h - 8}" rx="2" '
                   f'fill="{esc(color)}"><title>{esc(label)}: {v:.{nd}f} {esc(unit)}</title></rect>'
                   f'<text x="{left + bw + 5:.1f}" y="{y + 15}" class="val">{v:.{nd}f}</text>')
    hint = 'lower is better' if lower_better else 'higher is better'
    out.append(f'<text x="{w - 2}" y="16" class="tick" text-anchor="end">{esc(unit)} · {hint}</text></svg>')
    return ''.join(out)


def interval_svg(elements: list[str], cells: dict, title: str, signed: bool) -> str:
    """Per-element +/-2 sigma band (or 0..2 sigma for absolute errors) with the error marker; outliers in red."""
    k = max(1, len(elements))
    band = max(40, min(80, 330 // k))
    left, top, bottom = 52, 40, 58
    w = left + band * k + 12
    h = 210
    ymax = 1e-9
    for el in elements:
        c = cells.get(el) or {}
        for v in (c.get('err'), (c.get('sigma') or 0) * OUTLIER_SIGMA_K):
            if num(v) is not None:
                ymax = max(ymax, abs(v))
    ymax *= 1.15
    ylo = -ymax if signed else 0.0
    plot_h = h - top - bottom
    y_of = lambda v: top + (ymax - v) / (ymax - ylo) * plot_h          # noqa: E731
    out = [_svg_open(w, h, title), f'<text x="0" y="16" class="ct">{esc(title)}</text>']
    for t in _ticks(ylo, ymax):
        out.append(f'<line x1="{left}" y1="{y_of(t):.1f}" x2="{w - 8}" y2="{y_of(t):.1f}" class="grid"/>'
                   f'<text x="{left - 6}" y="{y_of(t) + 4:.1f}" class="tick" text-anchor="end">{t:g}</text>')
    out.append(f'<line x1="{left}" y1="{y_of(0):.1f}" x2="{w - 8}" y2="{y_of(0):.1f}" class="axis"/>'
               f'<text x="12" y="{top + plot_h / 2:.0f}" class="tick" transform="rotate(-90 12 {top + plot_h / 2:.0f})"'
               f' text-anchor="middle">{"signed" if signed else "|"}error (mm){"" if signed else "|"}</text>')
    for i, el in enumerate(elements):
        cx = left + band * (i + 0.5)
        c = cells.get(el) or {}
        sigma, err = num(c.get('sigma')), num(c.get('err'))
        if sigma is not None:
            hi = OUTLIER_SIGMA_K * sigma
            lo = -hi if signed else 0.0
            out.append(f'<rect x="{cx - band * 0.28:.1f}" y="{y_of(hi):.1f}" width="{band * 0.56:.1f}" '
                       f'height="{max(1.0, y_of(lo) - y_of(hi)):.1f}" class="sband"><title>{esc(el)}: '
                       f'±2σ = ±{hi:.3f} mm</title></rect>'
                       f'<line x1="{cx - band * 0.28:.1f}" y1="{y_of(hi):.1f}" x2="{cx + band * 0.28:.1f}" '
                       f'y2="{y_of(hi):.1f}" class="sedge"/>')
        if err is not None:
            flag = bool(c.get('reasons'))
            cls = 'pt bad' if flag else 'pt'
            tip = f'{el}: error {err:.3f} mm' + (f'; flagged: {", ".join(c["reasons"])}' if flag else '')
            out.append(f'<circle cx="{cx:.1f}" cy="{y_of(err):.1f}" r="{6 if flag else 4.5}" class="{cls}">'
                       f'<title>{esc(tip)}</title></circle>')
            if flag:
                out.append(f'<text x="{cx:.1f}" y="{y_of(err) - 10:.1f}" class="flagtxt" '
                           f'text-anchor="middle">▲</text>')
        elif sigma is None:
            out.append(f'<text x="{cx:.1f}" y="{y_of(0) - 6:.1f}" class="na" text-anchor="middle">n/a</text>')
        ly = h - bottom + 14
        out.append(f'<text x="{cx:.1f}" y="{ly}" class="lab" text-anchor="end" '
                   f'transform="rotate(-30 {cx:.1f} {ly})">{esc(short_element(el))}</text>')
    out.append('</svg>')
    return ''.join(out)


def loading_svg(elements: list[str], loadings: list[float], title: str, unsigned: bool = False) -> str:
    """Bars per element: signed loadings on [-1, 1], or an unsigned 0..1 profile when ``unsigned``."""
    k = len(elements)
    band = max(46, min(96, 560 // max(1, k)))
    left, top, bottom = 58, 30, 70
    w, h = left + band * k + 16, (180 if unsigned else 230)
    plot_h = h - top - bottom
    lo = 0.0 if unsigned else -1.0
    y_of = lambda v: top + (1 - v) / (1 - lo) * plot_h                  # noqa: E731
    out = [_svg_open(w, h, title), f'<text x="0" y="16" class="ct">{esc(title)}</text>']
    for t in ((0, 0.5, 1) if unsigned else (-1, -0.5, 0, 0.5, 1)):
        out.append(f'<line x1="{left}" y1="{y_of(t):.1f}" x2="{w - 8}" y2="{y_of(t):.1f}" '
                   f'class="{"axis" if t == 0 else "grid"}"/><text x="{left - 6}" y="{y_of(t) + 4:.1f}" '
                   f'class="tick" text-anchor="end">{t:g}</text>')
    for i, (el, v) in enumerate(zip(elements, loadings)):
        cx = left + band * (i + 0.5)
        y0, y1 = sorted((y_of(0), y_of(v)))
        out.append(f'<rect x="{cx - band * 0.25:.1f}" y="{y0:.1f}" width="{band * 0.5:.1f}" '
                   f'height="{max(1.0, y1 - y0):.1f}" class="{"lpos" if v >= 0 else "lneg"}"><title>{esc(el)}: '
                   f'{v:+.3f}</title></rect>')
        ly = h - bottom + 14
        out.append(f'<text x="{cx:.1f}" y="{ly}" class="lab" text-anchor="end" '
                   f'transform="rotate(-30 {cx:.1f} {ly})">{esc(short_element(el))}</text>')
    out.append('</svg>')
    return ''.join(out)


def meter_svg(value: float | None, cap: float) -> str:
    v = num(value)
    w = 90
    fill = 0 if v is None else max(0.0, min(1.0, v / cap)) * w
    return (f'<svg class="meter" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 8" width="{w}" height="8" aria-hidden="true">'
            f'<rect width="{w}" height="8" rx="2" class="mbg"/>'
            f'<rect width="{max(fill, 0.0):.1f}" height="8" rx="2" class="mfg"/></svg>')


# ================================================================ panels
def _badge(state: str, text: str | None = None) -> str:
    cls = {'pass': 'ok', 'fail': 'bad', 'warn': 'warn'}.get(state, 'na')
    default = {'pass': 'PASS', 'fail': 'FAIL', 'warn': 'WARN', 'not_run': 'NOT RUN'}.get(state, 'UNKNOWN')
    return f'<span class="badge {cls}">{esc(text or default)}</span>'


def seed_summary(seeds: list[int], limit: int = 12) -> str:
    """'10–19' for a contiguous run, else a capped list; O(n) in the number of seeds, never a dense range."""
    if not seeds:
        return ''
    if all(b - a == 1 for a, b in zip(seeds, seeds[1:])):
        return f'{seeds[0]}–{seeds[-1]}' if len(seeds) > 1 else str(seeds[0])
    shown = ', '.join(str(s) for s in seeds[:limit])
    return shown + (f', … ({len(seeds)} seeds)' if len(seeds) > limit else '')


def panel_header(results: dict, submissions: list[dict], title: str) -> str:
    runs = runs_of(results)
    seeds = sorted({r.get('seed') for r in runs if isinstance(r.get('seed'), int)})
    disclosure = results.get('disclosure') if isinstance(results.get('disclosure'), str) and \
        results.get('disclosure').strip() else DEFAULT_DISCLOSURE
    must_raw = results.get('must_report')
    must = [str(x) for x in must_raw if x is not None] if isinstance(must_raw, list) else []
    lines = [(m, 'results.json') for m in must]
    lines += [(m, 'protocol §5 (absent from results.json)') for m in REQUIRED_MUST_REPORT if m not in must]
    seed_txt = seed_summary(seeds)
    groups = group_submissions(submissions)
    sub_txt = '; '.join(f'{lv}/{sp}: {len(g)}' for (lv, sp), g in groups.items()) or '0'
    facts = [('Level', esc(level_name(results.get('level')))), ('Split', esc(split_name(results.get('split')))),
             ('n columns', esc(len(seeds))), ('Seeds', esc(seed_txt or '—')), ('Runs', esc(len(runs))),
             ('Backend', esc(results.get('backend', '—'))), ('Exposure (s)', fmt(results.get('exposure_s'), 4)),
             ('Commit', f'<code>{short_sha(results.get("commit"))}</code>'),
             ('Policy SHA-256', f'<code>{short_sha(results.get("policy_sha256"))}</code>'),
             ('Manifest SHA-256', f'<code>{short_sha(results.get("manifest_sha256"))}</code>'),
             ('Schema', esc(results.get('schema', '—'))), ('Submissions (level/split)', esc(sub_txt))]
    dl = ''.join(f'<div class="fact"><span>{k}</span><b>{v}</b></div>' for k, v in facts)
    mr = ''.join(f'<li><code class="verbatim">{esc(m)}</code> <span class="src">({esc(src)})</span></li>'
                 for m, src in lines)
    return (f'<section id="p1" class="panel"><h2>1 · Header &amp; mandatory disclosures</h2>'
            f'<div class="b8" role="note">{"" if "B-8" in str(disclosure) else "<b>B-8 digital-twin disclosure.</b> "}'
            f'{esc(disclosure)}</div>'
            f'<div class="facts">{dl}</div><h3>Required <code>must_report</code> lines (P-4, P-7)</h3>'
            f'<ul class="must">{mr}</ul>'
            f'<p class="note" id="split-note">Split governance (R-3): every results.json number on this page is from '
            f'the <b>{esc(split_name(results.get("split")))}</b> split of level '
            f'<b>{esc(level_name(results.get("level")))}</b> ({esc(split_description(results.get("split")))}). '
            f'Submissions are grouped separately by their own level and split (seed block).</p></section>')


def _score_cells(row: dict, digits: int) -> str:
    scores = ''.join(f'<td>{fmt(row[k], digits)}</td>' for k in ('total', 'accuracy', 'interval'))
    return (scores + f'<td>{fmt(row["coverage"], pct=True)} '
            f'<span class="dim">(worst {fmt(row["worst_coverage"], pct=True)})</span></td>')


def _budget_cell(row: dict) -> str:
    raw, charged, b = row['acquisitions'], row['acquisitions_charged'], row['binning']
    if charged is None:
        return f'{raw:g} raw frames' if raw is not None else '&mdash;'
    label = f'bin-{b:g}' if b is not None else 'raw'
    frames = f'<div class="dim">{raw:g} {label} frames</div>' if raw is not None else ''
    return (f'{charged:.2f} / {BUDGET_CAP:,} ({charged / BUDGET_CAP:.2%}) '
            f'{meter_svg(charged, BUDGET_CAP)}{frames}')


def panel_arms(results: dict) -> str:
    rows = arm_rows(results)
    calibrated = any('raw' in r for r in rows)
    paired = results.get('paired_vs_fixed_sweep') or {}
    paired = {canon_arm(k): v for k, v in paired.items() if isinstance(v, dict)} if isinstance(paired, dict) else {}
    body = []
    for r in rows:
        n_conv, n_done = as_count(r['n_converged']), as_count(r['n_completed'])
        conv = esc(f'{n_conv}/{n_done}') if n_conv is not None and n_done is not None else '&mdash;'
        label = (f'Calibrated · c = {fmt(r["calibration_c"])}' if 'raw' in r else 'Raw · c = 1.0')
        mode = f'<td>{label}</td>' if calibrated else ''
        body.append(
            f'<tr><td><span class="sw" style="background:{esc(arm_color(r["arm"]))}"></span>'
            f'<b>{esc(arm_label(r["arm"]))}</b><div class="dim">{esc(ARM_ROLE.get(r["arm"], ""))}</div></td>'
            f'{mode}{_score_cells(r, 4 if calibrated else 3)}<td>{fmt(r["axial"])}</td>'
            f'<td>{conv}</td><td>{fmt(r["chi2"])}</td><td class="acq">{_budget_cell(r)}</td></tr>')
        if 'raw' in r:
            body.append(f'<tr class="dim"><td></td><td>Raw · c = 1.0</td>{_score_cells(r["raw"], 4)}'
                        '<td colspan="4">Same estimates and acquisitions</td></tr>')
    mode_header = '<th>Interval scale</th>' if calibrated else ''
    table = (f'<table class="grid-t"><thead><tr><th>Arm</th>{mode_header}<th>Total</th><th>Accuracy</th><th>Interval</th>'
             '<th>±2σ coverage (mean / worst column)</th><th>Axial z MAE (mm)</th><th>Converged</th>'
             '<th>χ²/valid</th><th>Mean full acquisitions vs cap</th></tr></thead><tbody>' + ''.join(body) +
             '</tbody></table>')
    if not rows:
        table = '<p class="note">No arm aggregates or runs in this results file.</p>'
    charts = ''
    if rows:
        score_rows = [r for r in rows if 'raw' in r] if calibrated else rows
        title = 'Calibrated EDMORE total' if calibrated else 'Mean EDMORE total score'
        charts = ('<div class="charts">' +
                  hbar_svg([(arm_label(r['arm']), r['total'], arm_color(r['arm'])) for r in score_rows],
                           title + ' (0.6·A + 0.4·I)', 'score', nd=4 if calibrated else 3) +
                  hbar_svg([(arm_label(r['arm']), r['axial'], arm_color(r['arm'])) for r in rows],
                           'Mean axial z MAE (primary metric)', 'mm', lower_better=True) + '</div>')
    prow = []
    for arm in [a for a in ARM_ORDER if a in paired] + sorted(a for a in paired if a not in ARM_ORDER):
        p = paired[arm]
        ci = p.get('axial_mae_reduction_ci95_mm') or [None, None]
        tci = p.get('total_gain_ci95') or [None, None]
        ci = ci if isinstance(ci, (list, tuple)) and len(ci) == 2 else [None, None]
        tci = tci if isinstance(tci, (list, tuple)) and len(tci) == 2 else [None, None]
        prow.append(f'<tr><td>{esc(arm_label(arm))}</td><td>{esc(p.get("n_pairs", "—"))}</td>'
                    f'<td>{fmt(p.get("mean_axial_mae_reduction_mm"))} <span class="dim">[{fmt(ci[0])}, '
                    f'{fmt(ci[1])}]</span></td><td>{fmt_pct_value(p.get("rel_axial_mae_reduction_pct"))}</td>'
                    f'<td>{esc(p.get("axial_wins", "—"))} / {esc(p.get("axial_ties", "—"))} / '
                    f'{esc(p.get("axial_losses", "—"))}</td><td>{fmt(p.get("mean_total_gain"))} '
                    f'<span class="dim">[{fmt(tci[0])}, {fmt(tci[1])}]</span></td>'
                    f'<td>{fmt(p.get("mean_coverage_gain"), pct=True)}</td></tr>')
    diagnostic = 'Raw diagnostics (c = 1.0) · ' if calibrated else ''
    ptable = (f'<h3>{diagnostic}Paired against <code>gauss_newton_fixed_sweep</code> (whole-column pairs)</h3>' +
              ('<table class="grid-t"><thead><tr><th>Arm</th><th>n pairs</th><th>Mean axial MAE reduction (mm) '
               '[95% CI]</th><th>Relative</th><th>Wins / ties / losses</th><th>Mean total gain [95% CI]</th>'
               '<th>Coverage gain</th></tr></thead><tbody>' + ''.join(prow) + '</tbody></table>'
               '<p class="note">Positive reduction = the arm has lower axial MAE than the fixed sweep. A 95% CI '
               'that crosses 0 is not a demonstrated gain.</p>'
               if prow else '<p class="note">Paired comparison not available in this results file '
                            '(<code>paired_vs_fixed_sweep</code> is empty or missing).</p>'))
    return (f'<section id="p2" class="panel"><h2>2 · Paired arm comparison (B-5)</h2>{table}{charts}{ptable}'
            f'<p class="note">The organiser caps each column at {BUDGET_CAP:,} full acquisitions. The protocol matches every '
            f'iterating arm at the same per-column budget, so differences are design and solver effects, not '
            f'budget effects.</p></section>')


def panel_atlas(results: dict, submissions: list[dict], atlas_arm: str | None) -> str:
    parts = [f'<section id="p3" class="panel"><h2>3 · Axial error mode (collective-stretch check) &amp; '
             f'per-parameter calibration atlas</h2>']
    arm = canon_arm(atlas_arm) if atlas_arm else default_atlas_arm(results)
    if arm:
        elements, records = atlas_cells(results, arm)
        present = [c for rec in records for c in rec['cells'].values() if c['err'] is not None]
        signed = bool(present) and all(c['signed'] is True for c in present)    # homogeneous signed only
        mixed = bool(present) and not signed and any(c['signed'] is True for c in present)
        if not signed:                                   # never plot signed and absolute errors on one axis
            for rec in records:
                for c in rec['cells'].values():
                    if c['err'] is not None:
                        c['err'], c['signed'] = abs(c['err']), False
        sigma_keys = sorted({c['sigma_key'] for rec in records for c in rec['cells'].values() if c['sigma_key']})
        err_txt = ('signed error' if signed else
                   '|error| (signed and absolute errors mixed in the file; all shown as |error|)' if mixed else
                   '|error| (no signed error recorded)')
        parts.append(f'<p class="note">Arm <b>{esc(arm_label(arm))}</b>, parameter <code>z_mm</code> of each element; '
                     f'error shown as {esc(err_txt)}; '
                     f'σ = <code>{esc(", ".join(sigma_keys) or "n/a")}</code> (uninflated unless named '
                     f'otherwise). Flags (strict): <b>|err| &gt; {OUTLIER_SIGMA_K:g}σ</b> or '
                     f'<b>χ²_block/dof &gt; {OUTLIER_CHI2_DOF:g}</b> (run χ²/valid &gt; {OUTLIER_CHI2_DOF:g} when no '
                     f'block value).</p>')
        mode = dominant_mode(elements, records) if elements else None
        if mode and mode['kind'] == 'signed':
            kind = ('collective: all loadings share one sign' if mode['collective'] else
                    'mixed-sign: not a collective stretch/shift')
            parts.append('<div class="charts" id="mode-signed">' + loading_svg(
                elements, mode['loadings'],
                f'Leading signed error mode: {100 * mode["explained"]:.0f}% of Σerr² over {mode["n_rows"]} columns') +
                f'<p class="note mode">Leading mode is <b>{esc(kind)}</b>. Only a same-sign mode means the axial '
                f'errors of all elements move together across columns (a column-wide stretch/shift).</p></div>')
        elif mode:
            parts.append('<div class="charts" id="mode-magnitude">' + loading_svg(
                elements, mode['profile'], 'Mean |error| per element (unsigned, scaled to max)', unsigned=True) +
                f'<p class="note mode">{esc(MAGNITUDE_MODE_TITLE)}. Bars are the mean |error| per element over '
                f'{mode["n_rows"]} columns, scaled to the largest; no variance share and no direction is claimed.'
                f'</p></div>')
        if records:
            head = ''.join(f'<th title="{esc(el)}">{esc(short_element(el))}</th>' for el in elements)
            trs = []
            for rec in records:
                tds = []
                for el in elements:
                    c = rec['cells'].get(el)
                    if not c or c['ratio'] is None:
                        tds.append('<td class="na">&mdash;</td>')
                        continue
                    shade = min(1.0, c['ratio'] / 2.0)
                    cls = ' class="flag"' if c['reasons'] else ''
                    tip = '; '.join(c['reasons']) or 'within 2σ'
                    tds.append(f'<td{cls} style="background:rgba(214,96,77,{0.08 + 0.55 * shade:.2f})" '
                               f'title="{esc(tip)}">{c["ratio"]:.2f}{" ▲" if c["reasons"] else ""}</td>')
                rc = fmt(rec['run_chi2'])
                rcls = ' class="flag"' if rec['run_flag'] else ''
                trs.append(f'<tr data-seed="{esc(rec["seed"])}"><th>{esc(rec["tag"])}</th>{"".join(tds)}'
                           f'<td{rcls}>{rc}</td></tr>')
            parts.append('<h3>|err| / 2σ by column (&gt; 1.00 is outside the ±2σ interval and flagged)</h3>'
                         f'<table class="grid-t heat"><thead><tr><th>Seed</th>{head}<th>run χ²/valid</th></tr>'
                         f'</thead><tbody>{"".join(trs)}</tbody></table>')
            seeds = list(dict.fromkeys(rec['seed'] for rec in records))
            opts = ''.join(f'<option value="{esc(s)}">seed {esc(s)}</option>' for s in seeds)
            parts.append('<div class="filter" id="seed-filter" hidden><label>Show column: <select id="seedSel">'
                         f'<option value="all">all seeds</option>{opts}</select></label></div><div class="atlas">')
            for rec in records:
                parts.append(f'<figure data-seed="{esc(rec["seed"])}">' + interval_svg(
                    elements, rec['cells'], f'seed {rec["tag"]} · {arm_label(arm)}', signed) + '</figure>')
            parts.append('</div>')
        outl = find_outliers(results, arm)
        if outl:
            rows = ''.join(f'<tr><td>{esc(o["seed"])}{" · " + esc(o["slot"]) if o.get("slot") else ""}</td><td>{esc(o["element"])}</td><td>{fmt(o["err"])}</td>'
                           f'<td>{fmt(None if o["sigma"] is None else OUTLIER_SIGMA_K * o["sigma"])}</td>'
                           f'<td>{fmt(o["chi2_dof"], 2)}</td><td>{esc("; ".join(o["reasons"]))}</td></tr>'
                           for o in outl)
            parts.append(f'<h3 class="badh">High-leverage caustic / calibration outliers ({len(outl)})</h3>'
                         '<table class="grid-t" id="outliers"><thead><tr><th>Seed</th><th>Element</th>'
                         '<th>error (mm)</th><th>2σ (mm)</th><th>χ²/dof</th><th>Reason</th></tr></thead>'
                         f'<tbody>{rows}</tbody></table>')
        else:
            parts.append('<p class="note" id="outliers-none">No element of this arm exceeds the outlier rules.</p>')
    else:
        parts.append('<p class="note">No runs to draw for the atlas.</p>')
    for (lv, sp), group in group_submissions(submissions).items():
        figs = []
        for i, sub in group:
            cells, elements = {}, []
            for el, pars in as_dict(sub.get('estimates')).items():
                zz = pars.get('z_mm') if isinstance(pars, dict) else None
                if isinstance(zz, (list, tuple)) and len(zz) == 2:
                    elements.append(str(el))
                    cells[str(el)] = dict(err=None, sigma=num(zz[1]), reasons=[])
            if elements:
                figs.append(f'<figure data-sub="{i + 1}">' + interval_svg(
                    elements, cells, f'submission {i + 1} · seed {sub.get("seed", "?")} · submitted ±2σ', True) +
                    '</figure>')
        if figs:
            parts.append(f'<h3 class="subgroup" data-level="{esc(lv)}" data-split="{esc(sp)}">Submissions · level '
                         f'{esc(lv)} · split {esc(sp)}: reported ±2σ on <code>z_mm</code> (no truth on this side)'
                         f'</h3><div class="atlas">{"".join(figs)}</div>')
    parts.append('</section>')
    return ''.join(parts)


def identifiability_sources(results: dict, submissions: list[dict], atlas_arm: str | None) -> list[dict]:
    """Every identifiability source with its own level: the results.json posterior (``kind='posterior'``) and each
    submission's labels (``kind='submission'``, self-reported)."""
    out = []
    arm = canon_arm(atlas_arm) if atlas_arm else default_atlas_arm(results)
    post = posterior_labels(results, arm) if arm else {}
    if post:
        level, split = level_name(results.get('level')), split_name(results.get('split'))
        out.append(dict(kind='posterior', level=level, split=split,
                        name=f'posterior · {arm_label(arm)} · {split}', labels={k: v['label'] for k, v in post.items()}))
    for i, sub in enumerate(submissions):
        ident = as_dict(sub.get('identifiability'))
        out.append(dict(kind='submission', level=level_name(sub.get('level')), split=submission_split(sub),
                        name=f'submission {i + 1} · seed {sub.get("seed", "?")} · {submission_split(sub)}',
                        labels={str(k): v for k, v in ident.items() if v in LABELS}))
    return out


def level_summary(level: str, sources: list[dict]) -> dict:
    """Per-level comparison against the organisers' reference. Count deltas only for sources with FULL parameter
    coverage of that level (``n`` labels); per-parameter lifts only from posterior sources (never self-reported
    submissions); the L3 upstream-lever spotlight only when an L3 posterior exists."""
    ref = CRB_REFERENCE.get(level)
    rows, spot = [], []
    for src in sources:
        c = label_counts(src['labels'].values())
        n_lab = len(src['labels'])
        full = ref is not None and n_lab == ref['n']
        dwell = c['well'] - ref['counts']['well'] if full else None
        rows.append(dict(src=src, counts=c, n=n_lab, full=full, dwell=dwell))
        if src['kind'] == 'posterior' and level == 'L3' and ref is not None:
            for key, lbl in src['labels'].items():
                rl, _ = reference_label(level, key)
                if is_spotlight(key) and LABEL_RANK[lbl] > LABEL_RANK[rl]:
                    spot.append(f'{key} ({rl} → {lbl})')
    has_posterior = any(s['kind'] == 'posterior' for s in sources)
    return dict(ref=ref, rows=rows, spotlight=spot, has_posterior=has_posterior)


def panel_identifiability(results: dict, submissions: list[dict], atlas_arm: str | None) -> str:
    sources = identifiability_sources(results, submissions, atlas_arm)
    parts = ['<section id="p4" class="panel"><h2>4 · Cramér–Rao identifiability matrix (well / coarse / not)</h2>']
    calibrated = [r for r in arm_rows(results) if 'raw' in r]
    if calibrated:
        def counts(row):
            return ' / '.join(fmt(row['ident'].get(k), 2).removesuffix('0') for k in LABELS)

        parts.append(f'<h3>{esc(level_name(results.get("level")))} · Mean parameter counts per column</h3>'
                     '<table class="grid-t"><thead><tr><th>Arm</th><th>Locked c</th>'
                     '<th>Calibrated (well / coarse / not)</th><th>Raw · c = 1.0 (well / coarse / not)</th>'
                     '</tr></thead><tbody>')
        for r in calibrated:
            parts.append(f'<tr><td>{esc(arm_label(r["arm"]))}</td><td>{fmt(r["calibration_c"])}</td>'
                         f'<td><b>{counts(r)}</b></td><td class="dim">{counts(r["raw"])}</td></tr>')
        parts.append('</tbody></table><h3>Raw posterior diagnostics and supplied submission labels</h3>')
    parts.append('<p class="note">Raw posterior labels use the uninflated prior-regularised SD ratio: '
                 'well &lt; 0.10 ≤ coarse &lt; 0.50 ≤ '
                 'not. The organisers\' reference is a camera-only CRB on their own probe design (no '
                 '<code>beam_current_A</code>, no bidirectional hysteresis pairs). Every table below is scoped to ONE '
                 'level; sources of different levels are never compared. Arrows (↑/↓ against the reference) are shown '
                 'only for posterior labels computed from a results.json; submission labels are self-reported and shown '
                 'plainly.</p>')
    if not sources:
        parts.append('<p class="note">No posterior labels or submission identifiability supplied.</p></section>')
        return ''.join(parts)
    by_level: dict[str, list[dict]] = {}
    for src in sources:
        by_level.setdefault(src['level'], []).append(src)
    for level in sorted(by_level, key=_level_key):
        group = by_level[level]
        summ = level_summary(level, group)
        ref = summ['ref']
        parts.append(f'<div class="level-block" data-level="{esc(level)}"><h3>Level {esc(level)}</h3>')
        if ref:
            parts.append(f'<p class="note">Organisers\' camera-only CRB reference for {esc(level)}: '
                         f'<b class="refcounts">{ref["counts"]["well"]} well / {ref["counts"]["coarse"]} coarse / '
                         f'{ref["counts"]["not"]} not</b> (n = {ref["n"]}).</p>')
        else:
            parts.append('<p class="note">No organiser reference for this level; no comparison is made.</p>')
        srows = []
        for row in summ['rows']:
            c = row['counts']
            if ref is None:
                delta = '&mdash;'
            elif row['full']:
                delta = esc(f'{row["dwell"]:+d}')
            else:
                delta = esc(f'partial coverage {row["n"]}/{ref["n"]}: no Δ vs full reference')
            srows.append(f'<tr><td>{esc(row["src"]["name"])}</td><td>{esc(row["src"]["kind"])}</td>'
                         f'<td>{c["well"]}</td><td>{c["coarse"]}</td><td>{c["not"]}</td>'
                         f'<td>{esc(row["n"])}{"" if ref is None else "/" + esc(ref["n"])}</td>'
                         f'<td class="dwell">{delta}</td></tr>')
        parts.append('<table class="grid-t"><thead><tr><th>Source</th><th>Kind</th><th>well</th><th>coarse</th>'
                     '<th>not</th><th>Labelled / n</th><th>Δwell vs reference</th></tr></thead><tbody>' +
                     ''.join(srows) + '</tbody></table>')
        keys = []
        for src in group:
            keys += [k for k in src['labels'] if k not in keys]
        if keys:
            head = ''.join(f'<th>{esc(src["name"])}</th>' for src in group)
            trs = []
            for key in keys:
                rl, ratio = reference_label(level, key)
                tds = []
                for src in group:
                    lbl = src['labels'].get(key)
                    if lbl is None:
                        tds.append('<td class="na">&mdash;</td>')
                        continue
                    delta = ''
                    if rl is not None and src['kind'] == 'posterior':
                        delta = ('lift' if LABEL_RANK[lbl] > LABEL_RANK[rl] else
                                 'drop' if LABEL_RANK[lbl] < LABEL_RANK[rl] else 'same')
                    arrow = {'lift': ' ↑', 'drop': ' ↓'}.get(delta, '')
                    tds.append(f'<td class="lbl {esc(lbl)} {delta}">{esc(lbl)}{arrow}</td>')
                spot = (' <span class="tag">beam_current_A / hysteresis lever</span>'
                        if level == 'L3' and is_spotlight(key) else '')
                rtxt = (esc(rl) + (f' <span class="dim">({ratio:.3f})</span>' if ratio is not None else '')
                        if rl else '&mdash;')
                trs.append(f'<tr><td><code>{esc(key)}</code>{spot}</td><td class="lbl {esc(rl or "")}">{rtxt}</td>'
                           f'{"".join(tds)}</tr>')
            parts.append(f'<table class="grid-t ident"><thead><tr><th>Parameter ({esc(level)})</th>'
                         f'<th>Organiser CRB ref (ratio)</th>{head}</tr></thead><tbody>{"".join(trs)}</tbody></table>')
        if level == 'L3':
            if summ['spotlight']:
                parts.append('<p class="spot" id="l3-lift"><b>L3 posterior identifiability lift on upstream levers.</b> '
                             f'{esc("; ".join(summ["spotlight"]))}. Expected mechanism (SPEC-2.4 §2.4–2.5): noiseless '
                             '<code>beam_current_A</code> plus bidirectional same-excitation hysteresis pairs, which '
                             'the camera-only reference does not use.</p>')
            elif summ['has_posterior']:
                parts.append('<p class="note">No L3 upstream lever (c1/c2/c2_aperture/gun_deflector, hysteresis) is '
                             'lifted above the camera-only reference in the L3 posterior.</p>')
            else:
                parts.append('<p class="note" id="l3-no-claim">L3 lift not claimed: no L3 posterior results.json was '
                             'supplied; the submitted L3 labels are shown for context only.</p>')
        parts.append('</div>')
    parts.append('</section>')
    return ''.join(parts)


def tri_state(value) -> str:
    """Strict governance boolean: 'pass' only for ``True``, 'fail' only for ``False``; anything else (``None``,
    missing, the string ``"false"``, 1, ...) is 'unknown'."""
    return 'pass' if value is True else ('fail' if value is False else 'unknown')


def _shown_bool(value) -> str:
    return 'true' if value is True else ('false' if value is False else 'unknown')


def audit_items(results: dict) -> list[tuple[str, str, str, str]]:
    """(state, badge text, title, detail) per governance check. States: pass / fail / warn / unknown / not_run."""
    runs = runs_of(results)
    items = []
    inv = results.get('invariance_control')
    if isinstance(inv, dict):
        st = tri_state(inv.get('passed'))
        items.append((st, None, 'Arm-order invariance control',
                      f'{inv.get("control_name", "invariance")}: passed={_shown_bool(inv.get("passed"))}, '
                      f'n_pairs={inv.get("n_pairs", "—")}, max |paired axial MAE diff|='
                      f'{fmt(inv.get("max_paired_axial_mae_diff_mm"), 6)} mm, false alarm='
                      f'{fmt(inv.get("false_alarm_observed"), 3)}, blocks={_shown_bool(inv.get("blocks"))}'))
    else:
        items.append(('not_run', None, 'Arm-order invariance control',
                      'not recorded in this results file; it is a separate blocking run (protocol §4.2) and must be '
                      'cited from its own results.json.'))
    p2 = results.get('p2_identity_scan')
    has_hybrid = any(canon_arm(r.get('arm')) == 'hybrid_gn_ml_residual' for r in runs)
    if isinstance(p2, dict):
        items.append((tri_state(p2.get('passed')), None, 'P-2 identity scan',
                      f'passed={_shown_bool(p2.get("passed"))}; ' +
                      ', '.join(f'{k}={v}' for k, v in list(p2.items())[:6]
                                if k != 'passed' and not isinstance(v, (dict, list)))))
    else:
        items.append(('warn' if has_hybrid else 'not_run', 'NOT RUN', 'P-2 identity scan',
                      'not recorded; protocol §2 requires the re-scan on design_dev residual rows before any learned '
                      'component is trained' + (' (a hybrid ML arm is present).' if has_hybrid else '.')))
    leaked = results.get('shm_leaked_after')
    clean = results.get('shm_clean_after')
    n_leak = len(leaked) if isinstance(leaked, list) else None
    if clean is True and n_leak == 0:
        shm = 'pass'
    elif clean is False or (n_leak or 0) > 0:
        shm = 'fail'
    else:
        shm = 'unknown'
    items.append((shm, None, '/dev/shm hygiene',
                  f'clean after run={_shown_bool(clean)}, leaked entries={n_leak if n_leak is not None else "unknown"}, '
                  f'shared host active={_shown_bool(results.get("shm_shared_host_active"))}'))
    reps = [as_dict(r.get('policy_report')) for r in runs]
    vals = lambda k: [p[k] for p in reps if as_count(p.get(k)) is not None]   # noqa: E731
    if any(vals(k) for k in ('n_clipped_frames', 'n_low_count_frames')):
        clipped, low = sum(vals('n_clipped_frames')), sum(vals('n_low_count_frames'))
        valid, possible = sum(vals('n_valid')), sum(vals('n_possible'))
        items.append(('pass' if clipped == 0 and low == 0 else 'warn', None, 'Frames',
                      f'clipped={clipped}, low-count (<100)={low}, valid observables {valid:,}/{possible:,}'))
    else:
        items.append(('unknown', None, 'Frames', 'no clipped / low-count frame counts recorded'))
    if runs:
        g1 = [r.get('gate_g1_verified') for r in runs]
        cold = [r.get('oracle_cold_cache_verified') for r in runs]
        pins = {str(r.get('policy_sha256')) for r in runs if r.get('policy_sha256')}
        top = results.get('policy_sha256')
        pin_ok = len(pins) == 1 and (not top or str(top) in pins)
        if all(x is True for x in g1 + cold) and pin_ok:
            st = 'pass'
        elif any(x is False for x in g1 + cold) or len(pins) > 1 or (pins and top and str(top) not in pins):
            st = 'fail'
        else:
            st = 'unknown'
        items.append((st, None, 'Gate G1 / cold cache',
                      f'G1 verified {sum(x is True for x in g1)}/{len(runs)}, cold cache '
                      f'{sum(x is True for x in cold)}/{len(runs)}, distinct policy SHA {len(pins)}'))
        failed = [r for r in runs if isinstance(r.get('status'), str) and r['status'] != 'completed']
        unknown = [r for r in runs if not isinstance(r.get('status'), str)]
        st = 'fail' if failed else ('unknown' if unknown else 'pass')
        detail = f'{sum(is_completed(r) for r in runs)}/{len(runs)} completed'
        if unknown:
            detail += f', {len(unknown)} without a recorded status'
        if failed:
            detail += ': ' + '; '.join(' '.join(scrub_text(x) for x in (f'seed {r.get("seed")}', r.get('arm'),
                                                                         r.get('status'), r.get('error') or ''))
                                       for r in failed[:8])
        items.append((st, None, 'Run status', detail))
    else:
        items.append(('not_run', None, 'Gate G1 / cold cache', 'no runs in this results file'))
        items.append(('not_run', None, 'Run status', 'no runs in this results file'))
    m1 = results.get('gate_m1_timing_projection')
    if isinstance(m1, dict):
        caps = (m1.get('passes_2worker_cap'), m1.get('passes_serial_cap'))
        st = 'pass' if any(c is True for c in caps) else ('warn' if all(c is False for c in caps) else 'unknown')
        items.append((st, None, 'Gate M1 timing',
                      f'mean run wall {fmt(m1.get("mean_run_wall_s"), 0)} s; projected 5 pairs: serial '
                      f'{fmt(m1.get("projected_5_pairs_10_runs_serial_min"), 1)} min, 2-worker '
                      f'{fmt(m1.get("projected_5_pairs_10_runs_2worker_min"), 1)} min vs cap '
                      f'{fmt(m1.get("cap_min"), 0)} min (passes: 2-worker={_shown_bool(caps[0])}, '
                      f'serial={_shown_bool(caps[1])})'))
    else:
        items.append(('not_run', None, 'Gate M1 timing', 'no timing projection in this results file'))
    return items


def panel_audit(results: dict, atlas_arm: str | None) -> str:
    strip = ''.join(f'<div class="audit-item" data-check="{esc(t)}" data-state="{esc(st)}">{_badge(st, text)}<div>'
                    f'<b>{esc(t)}</b><div class="dim">{esc(d)}</div></div></div>'
                    for st, text, t, d in audit_items(results))
    caveats = caveat_lines(results, atlas_arm)
    cav = ''.join(f'<li>{esc(c)}</li>' for c in caveats)
    return (f'<section id="p5" class="panel"><h2>5 · Reliability &amp; governance audit</h2>'
            f'<div class="audit">{strip}</div><h3>Honest caveats (R-5)</h3><ul class="caveats">{cav}</ul></section>')


def caveat_lines(results: dict, atlas_arm: str | None) -> list[str]:
    rows = arm_rows(results)
    seeds = sorted({r.get('seed') for r in runs_of(results) if isinstance(r.get('seed'), int)})
    out = ['Digital twin only (B-8): all numbers come from the pinned simulator; no hardware transfer is shown.',
           f'Split "{split_name(results.get("split"))}" with n = {len(seeds)} columns: '
           f'{split_description(results.get("split"))}.']
    unconverged = [arm_label(r['arm']) for r in rows
                   if as_count(r['n_converged']) is not None and as_count(r['n_completed'])
                   and r['n_converged'] < r['n_completed'] and r['arm'] != 'nominal_design']
    if unconverged:
        out.append('Solver convergence flag not met on every column for: ' + ', '.join(unconverged) +
                   ' (estimates are still scored; read accuracy together with χ²/valid).')
    low_cov = [f'{arm_label(r["arm"])} ({100 * r["worst_coverage"]:.0f}%)' for r in rows
               if num(r['worst_coverage']) is not None and r['worst_coverage'] < 0.95 and r['arm'] != 'nominal_design']
    calibrated = [r for r in rows if 'raw' in r]
    if calibrated:
        factors = [f'{arm_label(r["arm"])} c = {r["calibration_c"]:.3f}' for r in calibrated
                   if r['calibration_c'] is not None]
        out.append('Calibrated scores and coverage use the locked interval multipliers (' +
                   (', '.join(factors) or 'values unavailable') + '). Raw diagnostics use c = 1.0.')
        if low_cov:
            out.append('Worst-column ±2σ coverage below the nominal 95% for: ' + ', '.join(low_cov) + '.')
    elif low_cov:
        out.append('Worst-column ±2σ coverage below the nominal 95% for: ' + ', '.join(low_cov) +
                   '; uninflated intervals are not yet calibrated (calibration_dev multiplier c pending or not '
                   'applied here).')
    paired = results.get('paired_vs_fixed_sweep') or {}
    if isinstance(paired, dict):
        for arm, p in paired.items():
            ci = p.get('axial_mae_reduction_ci95_mm') if isinstance(p, dict) else None
            if isinstance(ci, (list, tuple)) and len(ci) == 2 and None not in (num(ci[0]), num(ci[1])) and \
                    ci[0] <= 0 <= ci[1]:
                out.append(f'{arm_label(arm)} vs fixed sweep: the 95% CI of the axial MAE reduction crosses 0; '
                           'no gain is claimed.')
            elif isinstance(ci, (list, tuple)) and len(ci) == 2 and num(ci[1]) is not None and ci[1] < 0:
                out.append(f'{arm_label(arm)} vs fixed sweep: the whole 95% CI of the axial MAE reduction is below 0; '
                           'this arm is worse than the fixed sweep on this split.')
    out.append('Organiser CRB reference counts are for their own camera-only design and are a context line, not a '
               'like-for-like baseline for our acquisition budget.')
    out.append('Gate H3 is a screening filter only (≥4/5 wins occurs 19% of the time under a symmetric null).')
    return out


# ================================================================ page
CSS = """
:root{--fg:#1d2430;--dim:#5f6b7a;--line:#dde2e8;--bg:#f6f7f9;--card:#fff;--accent:#2f6fb0;--bad:#c0392b;
--warn:#b9770e;--ok:#2e7d4f}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,
sans-serif;color:var(--fg);background:var(--bg)}header.top{background:#16202c;color:#fff;padding:18px 28px}
header.top h1{margin:0;font-size:20px;font-weight:600}header.top p{margin:4px 0 0;color:#b8c2cf;font-size:13px}
nav{display:flex;gap:6px;flex-wrap:wrap;padding:10px 28px;background:#fff;border-bottom:1px solid var(--line);
position:sticky;top:0;z-index:2}nav a{color:var(--accent);text-decoration:none;padding:3px 10px;border-radius:12px;
border:1px solid var(--line);font-size:13px}nav a:hover{background:#eef3fa}main{max-width:1180px;margin:0 auto;
padding:18px 20px 40px}.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px 20px;
margin:0 0 18px}.panel h2{margin:0 0 10px;font-size:17px}.panel h3{font-size:14px;margin:16px 0 6px}
.b8{background:#fff6e0;border:1px solid #f0d58c;border-left:5px solid #e0a800;padding:10px 12px;border-radius:6px}
.facts{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;margin:12px 0}
.fact{border:1px solid var(--line);border-radius:6px;padding:6px 10px}.fact span{display:block;color:var(--dim);
font-size:12px}.fact b{font-weight:600}code{font:12px/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
background:#f1f3f6;padding:1px 4px;border-radius:3px}code.verbatim{white-space:pre-wrap;display:inline}
.must li{margin:4px 0}.src,.dim{color:var(--dim);font-size:12px}.note{color:var(--dim);font-size:13px}
table.grid-t{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}.grid-t th,.grid-t td{border-bottom:1px
solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}.grid-t thead th{background:#f3f5f8;
font-weight:600}.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
.charts{display:flex;flex-wrap:wrap;gap:14px;margin:10px 0}svg.chart{max-width:100%;height:auto;background:#fff}
svg .ct{font-size:13px;font-weight:600;fill:var(--fg)}svg .tick{font-size:10px;fill:var(--dim)}svg .lab{font-size:11px;
fill:var(--fg)}svg .val{font-size:11px;fill:var(--fg)}svg .na{font-size:11px;fill:var(--dim)}svg .grid{stroke:#eceff3}
svg .axis{stroke:#9aa1ab}svg .refline{stroke:var(--bad);stroke-dasharray:4 3}svg .sband{fill:#cfe0f3}
svg .sedge{stroke:#7aa6d6}svg .pt{fill:#2f6fb0;stroke:#fff;stroke-width:1.5}svg .pt.bad{fill:var(--bad);
stroke:#fff}svg .flagtxt{font-size:11px;fill:var(--bad)}svg .lpos{fill:#2f6fb0}svg .lneg{fill:#d6604d}
svg.meter{vertical-align:middle;margin-left:4px}svg .mbg{fill:#e7ebf0}svg .mfg{fill:var(--accent)}
.atlas{display:flex;flex-wrap:wrap;gap:10px}.atlas figure{margin:0;border:1px solid var(--line);border-radius:6px;
padding:4px}.heat td{text-align:center;font-variant-numeric:tabular-nums}td.flag{color:var(--bad);font-weight:700}
td.na{color:var(--dim)}.badh{color:var(--bad)}.filter{margin:8px 0}.lbl.well{color:var(--ok)}.lbl.coarse{
color:var(--warn)}.lbl.not{color:var(--bad)}td.lift{background:#e7f5ec;font-weight:600}td.drop{background:#fbeceb}
.tag{display:inline-block;font-size:11px;background:#efe9fb;color:#5b47a6;border-radius:10px;padding:0 7px;
margin-left:6px}.spot{background:#efe9fb;border-left:5px solid #6b5bb5;padding:8px 12px;border-radius:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:820px){.two{grid-template-columns:1fr}}
.audit{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px}.audit-item{display:flex;
gap:10px;align-items:flex-start;border:1px solid var(--line);border-radius:6px;padding:8px 10px}.badge{font-size:11px;
font-weight:700;border-radius:4px;padding:2px 7px;white-space:nowrap}.badge.ok{background:#e2f2e8;color:var(--ok)}
.badge.bad{background:#fbe3e0;color:var(--bad)}.badge.warn{background:#fff1d6;color:var(--warn)}.badge.na{
background:#eceff3;color:var(--dim)}.caveats li{margin:3px 0}footer{color:var(--dim);font-size:12px;text-align:center;
padding:10px}@media print{nav{display:none}.panel{break-inside:avoid}}
"""
JS = """
(function(){var box=document.getElementById('seed-filter');var sel=document.getElementById('seedSel');
if(!box||!sel){return;}box.hidden=false;sel.addEventListener('change',function(){var v=sel.value;
var els=document.querySelectorAll('#p3 [data-seed]');for(var i=0;i<els.length;i++){
els[i].style.display=(v==='all'||els[i].getAttribute('data-seed')===v)?'':'none';}});})();
"""


def render_dashboard(results: dict, submissions=(), title: str | None = None, atlas_arm: str | None = None) -> str:
    """The full HTML page as a string (no file I/O). Raises ValueError if a host path survived scrubbing."""
    submissions = [s for s in submissions if isinstance(s, dict)]
    level = level_name(results.get('level'))
    title = title or f'Challenge 2.4 · {level} column inversion — diagnostic reviewer dashboard'
    page = ''.join([
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f'<title>{esc(title)}</title><style>{CSS}</style></head><body>',
        f'<header class="top"><h1>{esc(title)}</h1><p>300 keV TEM column reverse engineering · level '
        f'{esc(level)} · split {esc(split_name(results.get("split")))} · digital-twin evidence only (B-8)</p></header>',
        '<nav><a href="#p1">1 Disclosures</a><a href="#p2">2 Arms</a><a href="#p3">3 Atlas</a>'
        '<a href="#p4">4 Identifiability</a><a href="#p5">5 Audit</a></nav><main>',
        panel_header(results, submissions, title),
        panel_arms(results),
        panel_atlas(results, submissions, atlas_arm),
        panel_identifiability(results, submissions, atlas_arm),
        panel_audit(results, atlas_arm),
        '</main><footer>Generated by build_column_2_4_dashboard.py · self-contained HTML + inline SVG, no external '
        'assets · MIT</footer>',
        f'<script>{JS}</script></body></html>\n'])
    leaks = html_findings(page)
    if leaks:
        raise ValueError(f'host-path or private-name leak in rendered page: {len(leaks)} finding(s)')
    return page


def html_findings(page: str) -> list[str]:
    """Problems that make the page unfit to publish: host paths, external references, and (when the repo's export
    audit is importable) its private-word / secret / e-mail findings."""
    out = [f'host path at offset {m.start()}' for m in _HOST_PATH.finditer(page)]
    for m in re.finditer(r'''(?:src|href)\s*=\s*["']?\s*(?:https?:|//)|@import|url\(\s*["']?(?:https?:|//)''',
                         page, re.I):
        out.append(f'external reference at offset {m.start()}')
    if _PE is not None:
        rep = dict(findings=[])
        _PE._scan_content('dashboard.html', page.encode('utf-8'), rep)
        out += [f'{f["check"]}: {f["detail"]}' for f in rep['findings']]
    else:
        for text in (page, html.unescape(page)):
            for i, line in enumerate(text.splitlines(), 1):
                reason = suspect_reason(line)
                if reason:
                    out.append(f'{reason} on line {i}')
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--results', required=True, help='Challenge 2.4 results.json')
    ap.add_argument('--submission', action='append', default=[], help='organiser-format submission JSON (repeat)')
    ap.add_argument('--out', help='output HTML path (default: stdout)')
    ap.add_argument('--title', help='page title')
    ap.add_argument('--atlas-arm', help='arm drawn in the atlas and identifiability panels '
                                        '(default gauss_newton_fixed_sweep)')
    args = ap.parse_args(argv)
    try:
        results = _cli_load(args.results, '--results')
        problems = validate_results_schema(results)
        subs = []
        for n, path in enumerate(args.submission, 1):
            sub = _cli_load(path, f'--submission #{n}')
            problems += [f'--submission #{n}: {p}' for p in validate_submission_schema(sub)]
            subs.append(sub)
        if problems:
            raise CliError('schema problem(s): ' + '; '.join(problems[:8]))
        try:
            page = render_dashboard(results, subs, title=args.title, atlas_arm=args.atlas_arm)
        except ValueError:
            raise CliError('refused: the rendered page failed the publish check (host path or private string)')
        if args.out:
            try:
                Path(args.out).write_text(page, encoding='utf-8')
            except OSError as exc:
                raise CliError(f'--out: cannot write the output file ({type(exc).__name__})')
            print(f'wrote {len(page.encode("utf-8")):,} bytes; publish findings: 0', file=sys.stderr)
        else:
            sys.stdout.write(page)
    except CliError as exc:
        print(f'error: {scrub_text(exc)}', file=sys.stderr)
        return 2
    except Exception as exc:                                   # never a traceback with host paths
        print(f'error: internal failure ({type(exc).__name__}); no page written', file=sys.stderr)
        return 3
    return 0


class CliError(Exception):
    """A user-facing CLI failure; the message never contains a file path."""


def _cli_load(path, what: str) -> dict:
    try:
        return load_json(path)
    except FileNotFoundError:
        raise CliError(f'{what}: file not found') from None
    except IsADirectoryError:
        raise CliError(f'{what}: is a directory, not a JSON file') from None
    except PermissionError:
        raise CliError(f'{what}: permission denied') from None
    except UnicodeDecodeError:
        raise CliError(f'{what}: not UTF-8 text') from None
    except json.JSONDecodeError as exc:
        raise CliError(f'{what}: malformed JSON (line {exc.lineno}, column {exc.colno})') from None
    except RecursionError:
        raise CliError(f'{what}: JSON nested too deeply') from None
    except ValueError:
        raise CliError(f'{what}: the top level must be a JSON object') from None
    except OSError as exc:
        raise CliError(f'{what}: cannot read the file ({type(exc).__name__})') from None


def validate_results_schema(results: dict) -> list[str]:
    """Container-type problems that would make the page wrong (not just sparse); empty list when usable."""
    out = []
    for key, kind in (('runs', list), ('arm_aggregates', dict), ('paired_vs_fixed_sweep', dict),
                      ('invariance_control', dict), ('p2_identity_scan', dict), ('must_report', list),
                      ('gate_m1_timing_projection', dict), ('shm_leaked_after', list)):
        if results.get(key) is not None and not isinstance(results[key], kind):
            out.append(f'{key} must be a {kind.__name__} or null')
    for key in ('level', 'split'):
        if results.get(key) is not None and not isinstance(results[key], str):
            out.append(f'{key} must be a string')
    if isinstance(results.get('runs'), list) and any(not isinstance(r, dict) for r in results['runs']):
        out.append('every entry of runs must be an object')
    return out


def validate_submission_schema(sub: dict) -> list[str]:
    out = []
    for key in ('estimates', 'identifiability'):
        if sub.get(key) is not None and not isinstance(sub[key], dict):
            out.append(f'{key} must be an object')
    if sub.get('level') is not None and sub.get('level') not in LEVEL_ORDER:
        out.append('level must be L1, L2 or L3')
    return out


if __name__ == '__main__':
    raise SystemExit(main())
