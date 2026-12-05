"""Build all-gene monthly tables, label histories and feature matrices.

Stage 1 (chronological, one month at a time): per-variant snapshot from
variant_summary plus per-variant aggregates of germline lab submissions,
including arrivals and revisions tracked across months by SCV accession.
Stage 2: label-state matrix (variants x months) and change-history features.
Stage 3: one feature matrix per prediction month (float32 .npy + ids).

Definitions follow backend/ml.py and backend/timing.py; the label is ClinVar's
official germline classification grouped into P/V/B/C/O.

Usage: python build.py stage0 (watch and parse as months arrive) | stage1 [FIRST LAST] | stage2 | stage3 | all
"""
import json, os, sys, time
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(os.environ.get('ALLGENES_DATA', '/Volumes/SamsungSSD/kerykeion-allgenes'))
MON, BUILD = ROOT / 'monthly', ROOT / 'build'
SNAP, FEAT = BUILD / 'snapshots', BUILD / 'features'
for p in (SNAP, FEAT): p.mkdir(parents=True, exist_ok=True)
CLASSES = 'PVBCO'


def month_list(first='2023-01', last='2026-12'):
    y, m = map(int, first.split('-')); ly, lm = map(int, last.split('-')); out = []
    while (y, m) <= (ly, lm):
        out.append(f'{y:04d}-{m:02d}'); m += 1
        if m == 13: y, m = y + 1, 1
    return out


MONTHS = month_list(os.environ.get('ALLGENES_FIRST', '2023-01'))  # override only for smoke tests
INDEX = {m: i + 1 for i, m in enumerate(MONTHS)}  # 1-based, like release_id


def group_code(values):
    v = values.fillna('').str.lower()
    conflict = v.str.contains('conflict')
    path = v.str.contains('pathogenic') & ~v.str.contains('benign')
    ben = v.str.contains('benign') & ~v.str.contains('pathogenic')
    unc = v.str.contains('uncertain') | v.str.startswith('vus')
    out = np.full(len(v), 4, np.int8)  # O
    out[unc.values] = 1; out[ben.values] = 2; out[path.values] = 0; out[conflict.values] = 3
    return out


def stars_code(values):
    v = values.fillna('').str.lower()
    out = np.zeros(len(v), np.int8)
    out[(v.str.contains('criteria provided') & ~v.str.startswith('no ')).values] = 1
    out[(v.str.contains('multiple submitters') & v.str.contains('no conflicts')).values] = 2
    out[v.str.contains('expert panel').values] = 3
    out[v.str.contains('practice guideline').values] = 4
    return out


def age_days(values, month):
    start = pd.Timestamp(month + '-01')
    d = pd.to_datetime(values.replace({'-': None, '': None, 'na': None}), format='%b %d, %Y', errors='coerce')
    age = (start - d).dt.days
    return age.fillna(-1).clip(lower=-1).astype(np.int32).values


def read(kind, month):
    return pd.read_csv(MON / f'{kind}_{month}.tsv.gz', sep='\t', dtype=str, keep_default_na=False, quoting=3, low_memory=False)


# ------------------------------------------------------------------ stage 0
PARSED = BUILD / 'parsed'; PARSED.mkdir(parents=True, exist_ok=True)


def parse(month):
    """Month-independent parsing (any order, as soon as a month arrives)."""
    v = read('variant_summary', month)
    single = v.GeneID.str.fullmatch(r'\d+') & (v.GeneID != '-1')
    v = v[single]
    v = v.assign(vid=v.VariationID.astype(np.int64)).drop_duplicates('vid')
    snap = pd.DataFrame(dict(
        vid=v.vid.values, gene_id=v.GeneID.astype(np.int32).values,
        group=group_code(v.ClinicalSignificance), stars=stars_code(v.ReviewStatus),
        n_submitters_vs=pd.to_numeric(v.NumberSubmitters, errors='coerce').fillna(0).astype(np.int16).values,
        n_conditions=pd.to_numeric(v.n_conditions, errors='coerce').fillna(0).astype(np.int16).values,
        last_eval_age=age_days(v.LastEvaluated, month),
        consequence=v.consequence.values, vtype=v.Type.values, origin=v.OriginSimple.values))
    s = read('submission_summary', month)
    s = s[(s.somatic != '1')]
    s = s.assign(vid=pd.to_numeric(s.VariationID, errors='coerce'))
    s = s[s.vid.isin(snap.vid)]
    scv = s.SCV.str.slice(3).str.split('.', n=1).str[0]
    s = s.assign(scv=pd.to_numeric(scv, errors='coerce')).dropna(subset=['scv'])
    s = s.assign(scv=s.scv.astype(np.int64), vid=s.vid.astype(np.int64)).drop_duplicates('scv')
    sub = pd.DataFrame(dict(scv=s.scv.values, vid=s.vid.values, submitter_name=pd.Categorical(s.Submitter.values),
                            group=group_code(s.ClinicalSignificance), eval_age=age_days(s.DateLastEvaluated, month)))
    snap.to_parquet(PARSED / f'{month}_v.parquet', index=False); sub.to_parquet(PARSED / f'{month}_s.parquet', index=False)
    return snap, sub


def parsed(month):
    if (PARSED / f'{month}_s.parquet').exists():
        return pd.read_parquet(PARSED / f'{month}_v.parquet'), pd.read_parquet(PARSED / f'{month}_s.parquet')
    return parse(month)


def stage0_watch():
    """Parse each month as soon as its files are on disk; exit when all 48 are parsed."""
    while True:
        todo = [m for m in reversed(MONTHS) if not (PARSED / f'{m}_s.parquet').exists()]
        if not todo: print('stage0: all months parsed', flush=True); return
        ready = [m for m in todo if (MON / f'receipt_{m}.json').exists()]
        if not ready: time.sleep(60); continue
        t = time.time(); snap, sub = parse(ready[0])
        print(json.dumps(dict(parsed=ready[0], variants=len(snap), submissions=len(sub), seconds=round(time.time() - t, 1))), flush=True)


# ------------------------------------------------------------------ stage 1
def stage1(first=MONTHS[0], last=MONTHS[-1]):
    months = month_list(first, last)
    state_path = BUILD / 'stage1_state.pkl'
    if months[0] != MONTHS[0] and state_path.exists():
        carry = pd.read_pickle(state_path)
    else:
        carry = dict(first_seen=pd.Series(dtype=np.int16), last_revised=pd.Series(dtype=np.int16),
                     prev_scv=None, prev_agg=None, submitters={}, month=None)
    for month in months:
        t = time.time(); m = INDEX[month]
        if carry['month'] is not None and INDEX[carry['month']] != m - 1:
            raise ValueError(f'Stage 1 must run chronologically: have {carry["month"]}, asked {month}')
        snap, s = parsed(month)
        snap = snap.set_index('vid')
        names = carry['submitters']
        for n in s.submitter_name.unique():
            if n not in names: names[n] = len(names)
        sub = pd.DataFrame(dict(scv=s.scv.values, vid=s.vid.values, submitter=s.submitter_name.map(names).astype(np.int32).values,
                                group=s.group.values, eval_age=s.eval_age.values)).set_index('scv')
        # Arrivals and revisions, tracked by SCV accession across months.
        fs = carry['first_seen']
        new = sub.index.difference(fs.index)
        fs = pd.concat([fs, pd.Series(np.int16(m), index=new)]); sub['first_seen'] = fs.reindex(sub.index).values
        lr = carry['last_revised']
        if carry['prev_scv'] is not None:
            prev = carry['prev_scv'].reindex(sub.index)
            # Revised = same SCV, different classification group or evaluation date.
            revised = prev.group.notna() & ((prev.group != sub.group) | _date_changed(prev.eval_age, sub.eval_age, month, carry['month']))
            rev_idx = sub.index[revised.values]
            lr = pd.concat([lr[~lr.index.isin(rev_idx)], pd.Series(np.int16(m), index=rev_idx)])
        sub['last_revised'] = lr.reindex(sub.index).fillna(-1).astype(np.int16).values

        g = sub.groupby('vid')
        agg = pd.DataFrame(dict(
            assertions=g.size(), submitters=g.submitter.nunique(),
            n_p=sub.assign(x=sub.group == 0).groupby('vid').x.sum(),
            n_vus=sub.assign(x=sub.group == 1).groupby('vid').x.sum(),
            n_b=sub.assign(x=sub.group == 2).groupby('vid').x.sum(),
            newest_evaluation_age=sub[sub.eval_age >= 0].groupby('vid').eval_age.min(),
            oldest_evaluation_age=sub[sub.eval_age >= 0].groupby('vid').eval_age.max(),
            evaluated=sub.assign(x=sub.eval_age >= 0).groupby('vid').x.sum(),
            releases_since_submission=m - g.first_seen.max(),
            arrivals_1=sub.assign(x=sub.first_seen > m - 1).groupby('vid').x.sum(),
            arrivals_3=sub.assign(x=sub.first_seen > m - 3).groupby('vid').x.sum(),
            arrivals_6=sub.assign(x=sub.first_seen > m - 6).groupby('vid').x.sum(),
            new_submitters_3=sub[sub.first_seen > m - 3].groupby('vid').submitter.nunique(),
            recent_revisions=sub.assign(x=sub.last_revised > m - 3).groupby('vid').x.sum()))
        agg = agg.reindex(snap.index)
        agg = agg.fillna({c: 0 for c in agg.columns if c not in ('newest_evaluation_age', 'oldest_evaluation_age', 'releases_since_submission')})
        agg['newest_evaluation_age'] = agg.newest_evaluation_age.fillna(-1); agg['oldest_evaluation_age'] = agg.oldest_evaluation_age.fillna(-1)
        agg['releases_since_submission'] = agg.releases_since_submission.fillna(0)
        prev_agg = carry['prev_agg']
        base = agg[['assertions', 'submitters', 'n_p', 'n_vus', 'n_b']]
        pa = prev_agg.reindex(snap.index) if prev_agg is not None else base
        pa = pa.fillna(base)  # variants new this month: delta 0 (as in backend/ml.py)
        for c, d in (('assertions', 'assertion_delta'), ('submitters', 'submitter_delta'), ('n_p', 'p_delta'), ('n_vus', 'v_delta'), ('n_b', 'b_delta')):
            agg[d] = base[c] - pa[c]
        out = snap.join(agg)
        num = out.select_dtypes('number').columns
        out[num] = out[num].astype(np.float32)
        for c in ('group', 'stars'): out[c] = out[c].astype(np.int8)
        out.reset_index().to_parquet(SNAP / f'{month}.parquet', index=False)
        carry.update(first_seen=fs, last_revised=lr, prev_scv=sub[['group', 'eval_age']], prev_agg=base, submitters=names, month=month)
        print(json.dumps(dict(month=month, variants=len(out), submissions=len(sub), new_scv=len(new),
                              groups={CLASSES[i]: int((out.group == i).sum()) for i in range(5)}, seconds=round(time.time() - t, 1))), flush=True)
    pd.to_pickle(carry, state_path)


def _date_changed(prev_age, cur_age, month, prev_month):
    """An SCV's evaluation date changed if its age did not advance by exactly the month gap."""
    if prev_month is None: return pd.Series(False, index=cur_age.index)
    gap = (pd.Timestamp(month + '-01') - pd.Timestamp(prev_month + '-01')).days
    p = prev_age.reindex(cur_age.index)
    both = (p >= 0) & (cur_age >= 0)
    return (both & ((cur_age - p) != gap)) | ((p >= 0) != (cur_age >= 0)) & p.notna()


# ------------------------------------------------------------------ stage 2
def stage2():
    ids = set()
    for month in MONTHS: ids.update(pd.read_parquet(SNAP / f'{month}.parquet', columns=['vid']).vid.tolist())
    ids = np.array(sorted(ids), np.int64); pos = pd.Series(np.arange(len(ids)), index=ids)
    states = np.full((len(ids), len(MONTHS) + 1), -1, np.int8); gene = np.zeros(len(ids), np.int32)
    for month in MONTHS:
        df = pd.read_parquet(SNAP / f'{month}.parquet', columns=['vid', 'group', 'gene_id'])
        i = pos[df.vid].values; states[i, INDEX[month]] = df.group.values; gene[i] = df.gene_id.values
    np.save(BUILD / 'ids.npy', ids); np.save(BUILD / 'states.npy', states); np.save(BUILD / 'gene.npy', gene)
    observed = states[:, 1:] >= 0
    rate = [float(((states[:, k] >= 0) & (states[:, k + 1] >= 0) & (states[:, k] != states[:, k + 1])).sum() /
                  max(1, ((states[:, k] >= 0) & (states[:, k + 1] >= 0)).sum())) for k in range(1, len(MONTHS))]
    info = dict(variants=len(ids), genes=int(len(np.unique(gene))), per_month_observed=observed.sum(0).tolist(),
                monthly_change_rate=dict(zip(MONTHS[1:], [round(r, 5) for r in rate])))
    (BUILD / 'stage2.json').write_text(json.dumps(info, indent=1)); print(json.dumps(info), flush=True)


# ------------------------------------------------------------------ stage 3
SNAPSHOT = ['stars', 'submitters', 'assertions', 'n_p', 'n_vus', 'n_b', 'pathogenic_share', 'uncertain_share',
            'benign_share', 'assertions_per_submitter', 'log_assertions', 'log_submitters']
HISTORY = ['history_length', 'past_changes', 'releases_since_change', 'change_density']
ACTIVITY = ['releases_since_submission', 'assertion_delta', 'submitter_delta', 'p_delta', 'v_delta', 'b_delta',
            'arrivals_1', 'arrivals_3', 'arrivals_6', 'new_submitters_3', 'recent_revision_share']
EVAL_AGE = ['newest_evaluation_age', 'oldest_evaluation_age', 'evaluation_missing_fraction']
CLASS = [f'class_{c}' for c in CLASSES]
VARIANT_FACTS = ['n_conditions', 'csq_missense', 'csq_nonsense', 'csq_frameshift', 'csq_intronic_splice', 'csq_synonymous',
                 'csq_inframe_indel', 'csq_utr', 'csq_other', 'type_snv', 'type_deletion', 'type_duplication', 'type_insertion', 'type_other']
COLUMNS = CLASS + SNAPSHOT + HISTORY + ACTIVITY + EVAL_AGE + VARIANT_FACTS


def stage3():
    ids = np.load(BUILD / 'ids.npy'); states = np.load(BUILD / 'states.npy'); pos = pd.Series(np.arange(len(ids)), index=ids)
    n = len(ids); history = np.zeros(n, np.int16); past = np.zeros(n, np.int16); last_change = np.full(n, -1, np.int16); first = np.full(n, -1, np.int16)
    for month in MONTHS:
        m = INDEX[month]; cur = states[:, m]; obs = cur >= 0
        # Change = consecutive observed months with different groups (backend/ml.py).
        if m > 1:
            prev = states[:, m - 1]; ch = obs & (prev >= 0) & (prev != cur)
            past[ch] += 1; last_change[ch] = m
        history[obs] += 1; first[obs & (first < 0)] = m
        df = pd.read_parquet(SNAP / f'{month}.parquet'); i = pos[df.vid].values
        a = df.assertions.clip(lower=1)
        f = pd.DataFrame(index=df.index)
        for k, c in enumerate(CLASSES): f[f'class_{c}'] = (df.group == k).astype(np.float32)
        for c in ('stars', 'submitters', 'assertions', 'n_p', 'n_vus', 'n_b'): f[c] = df[c]
        f['pathogenic_share'] = df.n_p / a; f['uncertain_share'] = df.n_vus / a; f['benign_share'] = df.n_b / a
        f['assertions_per_submitter'] = df.assertions / df.submitters.clip(lower=1)
        f['log_assertions'] = np.log1p(df.assertions); f['log_submitters'] = np.log1p(df.submitters)
        f['history_length'] = history[i]; f['past_changes'] = past[i]
        f['releases_since_change'] = m - np.where(last_change[i] > 0, last_change[i], first[i])
        f['change_density'] = past[i] / np.maximum(1, history[i] - 1)
        for c in ('releases_since_submission', 'assertion_delta', 'submitter_delta', 'p_delta', 'v_delta', 'b_delta',
                  'arrivals_1', 'arrivals_3', 'arrivals_6', 'new_submitters_3', 'newest_evaluation_age', 'oldest_evaluation_age'):
            f[c] = df[c]
        f['recent_revision_share'] = df.recent_revisions / a
        f['evaluation_missing_fraction'] = 1 - df.evaluated / a
        f['n_conditions'] = df.n_conditions
        for c in ('missense', 'nonsense', 'frameshift', 'intronic_splice', 'synonymous', 'inframe_indel', 'utr'):
            f[f'csq_{c}'] = (df.consequence == c).astype(np.float32)
        f['csq_other'] = (~df.consequence.isin(['missense', 'nonsense', 'frameshift', 'intronic_splice', 'synonymous', 'inframe_indel', 'utr'])).astype(np.float32)
        t = df.vtype.str.lower()
        f['type_snv'] = (t == 'single nucleotide variant').astype(np.float32); f['type_deletion'] = (t == 'deletion').astype(np.float32)
        f['type_duplication'] = (t == 'duplication').astype(np.float32); f['type_insertion'] = t.isin(['insertion', 'indel']).astype(np.float32)
        f['type_other'] = 1 - f[['type_snv', 'type_deletion', 'type_duplication', 'type_insertion']].sum(1)
        np.save(FEAT / f'x_{m:02d}.npy', f[COLUMNS].to_numpy(np.float32)); np.save(FEAT / f'ids_{m:02d}.npy', df.vid.to_numpy(np.int64))
        print(f'features {month}: {len(f)} variants', flush=True)
    (FEAT / 'columns.json').write_text(json.dumps(COLUMNS))


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'stage0': stage0_watch()
    if what in ('stage1', 'all'): stage1(*(sys.argv[2:4] if what == 'stage1' and len(sys.argv) >= 4 else ()))
    if what in ('stage2', 'all'): stage2()
    if what in ('stage3', 'all'): stage3()
