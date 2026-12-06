"""Bulk vs evidence-driven label changes (secondary analysis).

A label change in month m is *bulk* if one of the variant's new or edited
submissions that month came from a submitter who drove >= THRESHOLD label
changes in ClinVar that month (one lab re-submitting in bulk). Changes with no
new or edited submission that month (ClinVar recomputation, withdrawals) are
*no new submission*; the rest are *evidence-driven*. The threshold was fixed
from submitter volumes alone (99th percentile of submitter-months in 2026,
~1,000), before looking at any model score; 300 is shown as a check.

For each kind, the top-5% catch is the share of that kind of change found when
reviewing the 5% of variants ranked riskiest (same ranking, same 5%).
"""
import json, os, sys
import numpy as np, pandas as pd
import build as b, train_all as T

B = T.BUILD; OUT = T.REPORTS
METHODS = ['boosted_21_+_variant_facts', 'boosted_35', 'logistic_21_+_variant_facts', 'class_rate', 'constant']
NAMES = {'boosted_21_+_variant_facts': 'final model', 'boosted_35': 'boosted 35', 'logistic_21_+_variant_facts': 'logistic',
         'class_rate': 'label-only rate', 'constant': 'no skill'}


def change_kinds(threshold):
    """(vid, month index) -> 'bulk' | 'evidence' | 'no new submission' for every change in 2026."""
    st = np.load(B / 'states.npy'); ids = np.load(B / 'ids.npy')
    rd = lambda mo: pd.read_parquet(B / f'parsed/{mo}_s.parquet', columns=['scv', 'vid', 'submitter_name', 'group'])
    kinds = {}; prev = rd(b.MONTHS[35]); volumes = []
    for mo in b.MONTHS[36:]:
        m = b.INDEX[mo]; a, c = st[:, m - 1], st[:, m]; ch = (a >= 0) & (c >= 0) & (a != c); chv = ids[ch]
        cur = rd(mo); j = cur.join(prev.set_index('scv').group.rename('old'), on='scv')
        t = j[(j.old.isna() | (j.old != j.group)) & j.vid.isin(set(chv.tolist()))]
        vol = t.groupby('submitter_name', observed=True).vid.nunique()
        big = set(vol[vol >= threshold].index)
        volumes += [dict(month=mo, submitter=s, changes=int(n)) for s, n in vol[vol >= threshold].items()]
        bulk_v = set(t[t.submitter_name.isin(big)].vid.tolist()); any_v = set(t.vid.tolist())
        for v in chv.tolist():
            kinds[(v, m)] = 'bulk' if v in bulk_v else ('evidence' if v in any_v else 'no new submission')
        prev = cur
    return kinds, volumes


def catch(score, pos):
    _, block = np.unique(-score, return_inverse=True)
    return float(T.gain(np.bincount(block), np.bincount(block, pos.astype(float)), 0.05) / max(pos.sum(), 1))


def run(threshold):
    kinds, volumes = change_kinds(threshold); ids = np.load(B / 'ids.npy'); res = []
    for c in T.FINAL_TEST:
        for meth in METHODS:
            a = np.load(OUT / f'scores/final_table1__{meth}__{c}.npy')
            rows = a[:, 0].astype(int); s3 = a[:, 1]; occ = a[:, 3].astype(bool); d = a[:, 5].astype(int)
            kind = np.array(['' if not o else kinds.get((int(ids[r]), c + int(k)), 'no new submission') for r, o, k in zip(rows, occ, d)])
            r = dict(origin=c, method=NAMES[meth], all=catch(s3, occ))
            for k in ('evidence', 'bulk', 'no new submission'):
                r[k] = catch(s3, kind == k); r[f'n_{k}'] = int((kind == k).sum())
            res.append(r)
    df = pd.DataFrame(res); mean = df.groupby('method', sort=False).mean(numeric_only=True).drop(columns='origin')
    out = dict(threshold=threshold, rule=__doc__.strip(), bulk_submitter_months=volumes,
               mean=mean.reset_index().to_dict('records'), per_origin=res)
    (OUT / f'bulk_split_{threshold}.json').write_text(json.dumps(out, indent=1))
    print(f'threshold {threshold}'); print(mean.round(3).to_string(), flush=True)


if __name__ == '__main__':
    for th in (int(x) for x in (sys.argv[1:] or ['1000', '300'])): run(th)
