"""Development experiments on the three-gene data (BRCA1, BRCA2, TP53).

Internal only: these genes form the development set and never appear in the
paper's results. Same discrete-time hazard model as backend/timing.py, but
standalone (reads exported CSVs, no database) so feature sets, labels and
cohorts can be varied quickly.

Usage: python dev3.py [experiment ...]   (default: all)
"""
import json, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score, roc_auc_score
from sksurv.metrics import concordance_index_ipcw, cumulative_dynamic_auc
from sksurv.util import Surv

warnings.filterwarnings('ignore')
import os
ROOT = Path(os.environ.get('ALLGENES_DATA', '/Volumes/SamsungSSD/kerykeion-allgenes'))
DATA = ROOT / 'threegene'
OUT = ROOT / 'reports/dev3'; OUT.mkdir(parents=True, exist_ok=True)
MAX_MONTHS = 6
CLASSES = 'PVBCO'

GROUPS = {
    'class': ['class_P', 'class_V', 'class_B', 'class_C', 'class_O'],
    'snapshot': ['stars', 'submitters', 'assertions', 'n_p', 'n_vus', 'n_b', 'pathogenic_share', 'uncertain_share',
                 'benign_share', 'assertions_per_submitter', 'log_assertions', 'log_submitters'],
    'change_history': ['history_length', 'past_changes', 'releases_since_change', 'change_density'],
    'submission_activity': ['releases_since_submission', 'assertion_delta', 'submitter_delta', 'p_delta', 'v_delta',
                            'b_delta', 'arrivals_1', 'arrivals_3', 'arrivals_6', 'new_submitters_3', 'recent_revision_share'],
    'evaluation_age': ['newest_evaluation_age', 'oldest_evaluation_age', 'evaluation_missing_fraction'],
    'gene': ['gene_BRCA1', 'gene_BRCA2', 'gene_TP53'],
}
ALL = [f for g in GROUPS.values() for f in g]
TEST_ORIGINS = list(range(14, 21))  # 3 months of follow-up available (last release 23)


# ---------------------------------------------------------------- data
class Data:
    def __init__(self, label='aggregate_class'):
        st = pd.read_csv(DATA / 'state.csv.gz')
        self.release_count = int(st.release_id.max())
        self.ids = np.sort(st.variant_id.unique()); self.lookup = pd.Series(np.arange(len(self.ids)), index=self.ids)
        self.states = np.full((len(self.ids), self.release_count + 1), -1, np.int8)
        codes = st[label].fillna('O').map({c: i for i, c in enumerate(CLASSES)}).fillna(4).astype(np.int8)
        self.states[self.lookup[st.variant_id].values, st.release_id.values] = codes.values
        gene = pd.read_csv(DATA / 'variant.csv.gz').set_index('variant_id').gene_id
        self.gene = gene.reindex(self.ids).values
        feats = pd.read_csv(DATA / 'features.csv.gz')
        self.x = {}
        for origin, part in feats.groupby('origin_release_id'):
            f = pd.DataFrame([json.loads(s) for s in part.features]); f.index = part.variant_id.values
            count = f.assertions.clip(lower=1)
            f['pathogenic_share'] = f.n_p / count; f['uncertain_share'] = f.n_vus / count; f['benign_share'] = f.n_b / count
            f['change_density'] = f.past_changes / (f.history_length - 1).clip(lower=1)
            f['assertions_per_submitter'] = f.assertions / f.submitters.clip(lower=1)
            f['log_assertions'] = np.log1p(f.assertions); f['log_submitters'] = np.log1p(f.submitters)
            # Class flags follow the chosen label so features and outcome agree.
            cur = self.states[self.lookup[f.index].values, origin]
            for i, c in enumerate(CLASSES): f[f'class_{c}'] = (cur == i).astype(int)
            self.x[int(origin)] = f[ALL].astype(np.float32)

    def followup(self, origin, cutoff, ids):
        s = self.states[self.lookup[ids].values]
        n = len(s); duration = np.zeros(n, np.int16); event = np.zeros(n, bool)
        active = s[:, origin] >= 0; initial = s[:, origin]
        for step in range(1, min(MAX_MONTHS, cutoff - origin) + 1):
            active &= s[:, origin + step] >= 0; duration[active] = step
            changed = active & (s[:, origin + step] != initial); event[changed] = True; active &= ~changed
        return duration, event

    def frame(self, origin, cols, exclude_o=False):
        f = self.x[origin]
        if exclude_o: f = f[f.class_O == 0]
        return f.index.values, f[cols].values

    def person_period(self, origins, cutoff, cols, exclude_o=False, seed=42, p=.025):
        rng = np.random.default_rng(seed); xs, ys, ws = [], [], []
        for o in origins:
            ids, x = self.frame(o, cols, exclude_o); d, e = self.followup(o, cutoff, ids)
            for step in range(1, min(MAX_MONTHS, cutoff - o) + 1):
                risk = d >= step; y = e & (d == step); keep = risk & (y | (rng.random(len(x)) < p))
                if keep.any():
                    xs.append(np.column_stack([x[keep], np.full(keep.sum(), step)])); ys.append(y[keep])
                    ws.append(np.where(y[keep], 1., 1 / p))
        return np.concatenate(xs), np.concatenate(ys).astype(int), np.concatenate(ws)


# ---------------------------------------------------------------- models
def logit(p): p = np.clip(p, 1e-7, 1 - 1e-7); return np.log(p / (1 - p))


class Hazard:
    def __init__(self, kind, cols): self.kind, self.cols = kind, cols

    def fit(self, data, cutoff, exclude_o=False):
        fit_end = cutoff - 3
        if self.kind in ('constant', 'class'):
            x, y, w = data.person_period(range(1, cutoff), cutoff, GROUPS['class'], exclude_o)
            self.g = float(np.average(y, weights=w)); self.rates = {}
            for c in range(5):
                t = x[:, c] == 1; self.rates[c] = (float((w[t] * y[t]).sum()) + 500 * self.g) / (float(w[t].sum()) + 500)
            return self
        x, y, w = data.person_period(range(1, fit_end), fit_end, self.cols, exclude_o)
        w = w * len(w) / w.sum(); self.scaler = None
        if self.kind == 'logistic':
            self.scaler = StandardScaler().fit(x, sample_weight=w)
            self.m = LogisticRegression(C=.05, max_iter=500).fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            self.m = HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=7, min_samples_leaf=150, l2_regularization=30,
                                                    learning_rate=.05, early_stopping=False, random_state=42).fit(x, y, sample_weight=w)
        cx, cy, cw = data.person_period(range(fit_end, cutoff), cutoff, self.cols, exclude_o, seed=43)
        self.cal = LogisticRegression(C=100, max_iter=300).fit(logit(self.raw(cx))[:, None], cy, sample_weight=cw * len(cw) / cw.sum())
        return self

    def raw(self, x): return self.m.predict_proba(self.scaler.transform(x) if self.scaler is not None else x)[:, 1]

    def hazards(self, data, origin, exclude_o=False):
        if self.kind in ('constant', 'class'):
            ids, x = data.frame(origin, GROUPS['class'], exclude_o)
            h = np.full(len(x), self.g) if self.kind == 'constant' else np.array([self.rates[int(np.argmax(r))] for r in x])
            return ids, np.repeat(h[:, None], MAX_MONTHS, 1)
        ids, x = data.frame(origin, self.cols, exclude_o)
        return ids, np.column_stack([self.cal.predict_proba(logit(self.raw(np.column_stack([x, np.full(len(x), s)])))[:, None])[:, 1]
                                     for s in range(1, MAX_MONTHS + 1)])


# ---------------------------------------------------------------- metrics
def evaluate(data, model, origin, exclude_o=False, return_scores=False):
    ids, h = model.hazards(data, origin, exclude_o)
    cum = 1 - np.cumprod(1 - h, axis=1)
    d, e = data.followup(origin, data.release_count, ids)
    keep = d > 0  # observed at least one further month
    d, e, cum, ids = d[keep], e[keep], cum[keep], ids[keep]
    out = dict(origin=origin, n=int(len(d)), events=int(e.sum()))
    y = Surv.from_arrays(e, d.astype(float))
    tau = float(min(d.max(), MAX_MONTHS))
    try: out['c_uno'] = float(concordance_index_ipcw(y, y, cum[:, -1], tau=tau - 1e-9)[0])
    except Exception: out['c_uno'] = None
    # 3-month outcome among variants with known status at 3 months.
    k = 3; occurred = e & (d <= k); known = occurred | (d >= k)
    out['events_3m'] = int(occurred.sum()); out['base_rate_3m'] = float(occurred[known].mean())
    s3 = cum[:, k - 1]
    if occurred[known].sum():
        out['ap_3m'] = float(average_precision_score(occurred[known], s3[known]))
        out['lift_3m'] = out['ap_3m'] / out['base_rate_3m']
        out['auc_3m_known'] = float(roc_auc_score(occurred[known], s3[known]))
        top = np.argsort(-s3, kind='stable')[:max(1, int(np.ceil(.05 * len(s3))))]
        out['recall_top5_3m'] = float(occurred[top].sum() / occurred.sum())
    try: out['auc_3m_ipcw'] = float(cumulative_dynamic_auc(y, y, s3, times=[k])[0][0])
    except Exception: out['auc_3m_ipcw'] = None
    if return_scores: out['_scores'] = (ids, s3, occurred, known)
    return out


def run(name, data, kind, cols, origins=TEST_ORIGINS, exclude_o=False):
    t = time.time(); rows = []
    for o in origins:
        m = Hazard(kind, cols).fit(data, o, exclude_o); rows.append(evaluate(data, m, o, exclude_o))
    df = pd.DataFrame(rows); summary = dict(name=name, kind=kind, n_features=len(cols), seconds=round(time.time() - t, 1))
    for c in ['c_uno', 'auc_3m_ipcw', 'auc_3m_known', 'ap_3m', 'lift_3m', 'recall_top5_3m', 'base_rate_3m']:
        summary[c] = float(df[c].mean()) if c in df and df[c].notna().any() else None
    summary['events_3m_total'] = int(df.events_3m.sum())
    print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in summary.items()}), flush=True)
    return summary, df


# ---------------------------------------------------------------- experiments
def without(*groups): return [f for f in ALL if not any(f in GROUPS[g] for g in groups)]


def exp_baselines(data):
    return [run(n, data, k, c)[0] for n, k, c in [('constant', 'constant', []), ('class (= first-order Markov)', 'class', []),
                                                  ('logistic, all', 'logistic', ALL), ('boosted, all', 'boosted', ALL)]]


def exp_gene(data):
    return [run('boosted, all', data, 'boosted', ALL)[0], run('boosted, no gene', data, 'boosted', without('gene'))[0]]


def exp_ablation(data):
    res = [run('boosted, no gene (reference)', data, 'boosted', without('gene'))[0]]
    for g in GROUPS:
        if g == 'gene': continue
        res.append(run(f'drop {g}', data, 'boosted', without('gene', g))[0])
        res.append(run(f'only {g}', data, 'boosted', GROUPS[g])[0])
    return res


def exp_label(data):
    off = Data('official_class')
    return [run('reconstructed label', data, 'boosted', without('gene'))[0],
            run('official label', off, 'boosted', without('gene'))[0],
            run('official label, class baseline', off, 'class', [])[0]]


def exp_cohort(data):
    return [run('all start groups', data, 'boosted', without('gene'))[0],
            run('exclude start group O', data, 'boosted', without('gene'), exclude_o=True)[0],
            run('exclude O, class baseline', data, 'class', [], exclude_o=True)[0]]


def exp_logo(data):
    """Leave-one-gene-out: train without a gene, test on it (gene flags removed)."""
    cols = without('gene'); res = []
    names = {672: 'BRCA1', 675: 'BRCA2', 7157: 'TP53'}
    for gid, name in names.items():
        for mode in ('seen', 'unseen'):
            rows = []
            for o in TEST_ORIGINS:
                keep_train = data.gene != gid if mode == 'unseen' else np.ones(len(data.ids), bool)
                sub = _subset(data, keep_train)
                m = Hazard('boosted', cols).fit(sub, o)
                test = _subset(data, data.gene == gid)
                rows.append(evaluate(test, m, o))
            df = pd.DataFrame(rows)
            s = dict(name=f'{name} ({mode} in training)', events_3m_total=int(df.events_3m.sum()),
                     **{c: float(df[c].mean()) for c in ['c_uno', 'auc_3m_known', 'ap_3m', 'lift_3m', 'recall_top5_3m'] if df[c].notna().any()})
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}), flush=True); res.append(s)
    return res


def _subset(data, mask):
    import copy
    sub = copy.copy(data); keep_ids = set(data.ids[mask])
    sub.x = {o: f[f.index.isin(keep_ids)] for o, f in data.x.items()}
    return sub


EXPERIMENTS = dict(baselines=exp_baselines, gene=exp_gene, ablation=exp_ablation, label=exp_label, cohort=exp_cohort, logo=exp_logo)

if __name__ == '__main__':
    wanted = sys.argv[1:] or list(EXPERIMENTS)
    t = time.time(); data = Data(); print(f'loaded in {time.time() - t:.0f}s: {len(data.ids)} variants, {data.release_count} releases', flush=True)
    for name in wanted:
        print(f'=== {name}', flush=True)
        res = EXPERIMENTS[name](data)
        (OUT / f'{name}.json').write_text(json.dumps(res, indent=1))
