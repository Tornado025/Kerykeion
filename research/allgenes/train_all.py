"""All-gene training and evaluation (development and final runs).

Same discrete-time hazard model and protocol as backend/timing.py and dev3.py:
train on prediction months up to c-4 (outcomes cut at c-3), Platt-calibrate on
c-3..c-1, predict at c. All change months are kept; no-change months are
sampled at rate P_NEG and weighted 1/P_NEG.

Modes
  dev    development genes only; nothing after Dec 2025 (month 36) is read.
  final  evaluation genes only (development genes excluded); 2026 test months.

Usage: python train_all.py cache | devgenes | dev EXPERIMENT | final EXPERIMENT
"""
import json, os, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from fastc import uno_c

warnings.filterwarnings('ignore')
ROOT = Path(os.environ.get('ALLGENES_DATA', '/Volumes/SamsungSSD/kerykeion-allgenes'))
BUILD, FEAT = ROOT / 'build', ROOT / 'build/features'
REPORTS = ROOT / os.environ.get('ALLGENES_REPORTS', 'reports'); REPORTS.mkdir(exist_ok=True)
# ALLGENES_EVAL=all: final runs train and score on every gene, development genes included.
# Design choices still come from the development runs (2025 data only), so 2026 stays unseen for every gene.
EVAL_ALL = os.environ.get('ALLGENES_EVAL') == 'all'
COLUMNS = json.loads((FEAT / 'columns.json').read_text()) if (FEAT / 'columns.json').exists() else []
MAX_MONTHS, P_NEG, WARMUP = 6, float(os.environ.get('P_NEG', '0.005')), 7
CACHE = BUILD / f'pp_{P_NEG}'; CACHE.mkdir(parents=True, exist_ok=True)
LAST = 48            # Dec 2026
DEV_CUTOFF = 36      # Dec 2025: development never reads later outcomes
DEV_TEST = list(range(25, 34))    # Jan-Sep 2025 (3-month outcomes by Dec 2025)
FINAL_TEST = list(range(37, 46))  # Jan-Sep 2026 (3-month outcomes by Dec 2026)
UNSEEN_TEST = [37, 41, 45]
if os.environ.get('ALLGENES_SMOKE'):  # tiny time settings for a pipeline smoke test only
    LAST = int(os.environ['ALLGENES_SMOKE']); WARMUP = 1; DEV_CUTOFF = LAST - 1
    DEV_TEST = [LAST - 4]; FINAL_TEST = [LAST - 3]; UNSEEN_TEST = [LAST - 3]

G = dict(
    class_=[f'class_{c}' for c in 'PVBCO'],
    snapshot=['stars', 'submitters', 'assertions', 'n_p', 'n_vus', 'n_b', 'pathogenic_share', 'uncertain_share', 'benign_share',
              'assertions_per_submitter', 'log_assertions', 'log_submitters'],
    history=['history_length', 'past_changes', 'releases_since_change', 'change_density'],
    activity=['releases_since_submission', 'assertion_delta', 'submitter_delta', 'p_delta', 'v_delta', 'b_delta', 'arrivals_1',
              'arrivals_3', 'arrivals_6', 'new_submitters_3', 'recent_revision_share'],
    eval_age=['newest_evaluation_age', 'oldest_evaluation_age', 'evaluation_missing_fraction'],
    variant=['n_conditions', 'csq_missense', 'csq_nonsense', 'csq_frameshift', 'csq_intronic_splice', 'csq_synonymous',
             'csq_inframe_indel', 'csq_utr', 'csq_other', 'type_snv', 'type_deletion', 'type_duplication', 'type_insertion', 'type_other'])
SEL21 = G['class_'] + G['snapshot'] + G['history']
FULL35 = SEL21 + G['activity'] + G['eval_age']


def idx(cols): return [COLUMNS.index(c) for c in cols]


# History window (fix, 5 Dec 2026). Our archive starts in Jan 2023, so uncapped
# history features mostly count months since Jan 2023: they follow the calendar,
# not the variant, and test months see values training rarely saw. With a window
# of K months every history feature looks back at most K months, so it means the
# same thing in every month. HIST_WINDOW=0 keeps the original features.
HIST_WINDOW = int(os.environ.get('HIST_WINDOW', '0'))
_STATES = None


def window_history(x, rows, origin, k=None):
    k = HIST_WINDOW if k is None else k
    if not k: return x
    global _STATES
    if _STATES is None: _STATES = np.load(BUILD / 'states.npy', mmap_mode='r')
    x = np.array(x, dtype=np.float32, copy=True); h, p, r, d = idx(G['history'])
    lo = max(0, origin - k); s = np.asarray(_STATES[:, lo:origin + 1])[rows]
    obs = s[:, -k:] >= 0; changed = (s[:, 1:] >= 0) & (s[:, :-1] >= 0) & (s[:, 1:] != s[:, :-1])
    x[:, h] = obs.sum(1); x[:, p] = changed[:, -k:].sum(1)
    x[:, r] = np.minimum(x[:, r], k); x[:, d] = x[:, p] / np.maximum(1, x[:, h] - 1)
    return x


# ------------------------------------------------------------------ data
class Data:
    def __init__(self):
        self.ids = np.load(BUILD / 'ids.npy'); self.states = np.load(BUILD / 'states.npy'); self.gene = np.load(BUILD / 'gene.npy')
        self.pos = pd.Series(np.arange(len(self.ids)), index=self.ids)

    def followup(self, rows, origin, cutoff):
        s = self.states[rows]; n = len(rows); d = np.zeros(n, np.int16); e = np.zeros(n, bool)
        active = s[:, origin] >= 0; init = s[:, origin]
        for step in range(1, min(MAX_MONTHS, cutoff - origin) + 1):
            active &= s[:, origin + step] >= 0; d[active] = step
            ch = active & (s[:, origin + step] != init); e[ch] = True; active &= ~ch
        return d, e

    def matrix(self, origin):
        ids = np.load(FEAT / f'ids_{origin:02d}.npy'); x = np.load(FEAT / f'x_{origin:02d}.npy', mmap_mode='r')
        rows = self.pos[ids].values
        keep = self.states[rows, origin] <= 3  # cohort: current group P/V/B/C (O excluded)
        return rows[keep], window_history(np.asarray(x[keep]), rows[keep], origin)


def build_cache(data):
    """Per origin: all events + sampled non-events for steps 1..6, full follow-up to Dec 2026.
    A row (origin, step) is valid for any cutoff >= origin+step, so one cache serves every fit."""
    for o in range(WARMUP, LAST):
        path = CACHE / f'pp_{o:02d}.npz'
        if path.exists(): continue
        rows, x = data.matrix(o); d, e = data.followup(rows, o, LAST)
        rng = np.random.default_rng(1000 + o); parts = []
        for step in range(1, min(MAX_MONTHS, LAST - o) + 1):
            risk = d >= step; y = e & (d == step); keep = risk & (y | (rng.random(len(x)) < P_NEG))
            k = np.flatnonzero(keep)
            parts.append((k, np.full(len(k), step, np.int8), y[k]))
        k = np.concatenate([p[0] for p in parts])
        np.savez(path, x=x[k], rows=rows[k], step=np.concatenate([p[1] for p in parts]), y=np.concatenate([p[2] for p in parts]))
        print(f'cache origin {o}: {len(k)} rows, {int(sum(p[2].sum() for p in parts))} events', flush=True)


def person_period(origins, cutoff, cols, gene_ok):
    ci = idx(cols); xs, ys, ws = [], [], []
    for o in origins:
        z = np.load(CACHE / f'pp_{o:02d}.npz')
        ok = (o + z['step'] <= cutoff) & gene_ok[z['rows']]
        xo = window_history(z['x'][ok], z['rows'][ok], o)
        xs.append(np.column_stack([xo[:, ci], z['step'][ok]])); y = z['y'][ok]; ys.append(y)
        ws.append(np.where(y, 1.0, 1.0 / P_NEG))
    return np.concatenate(xs).astype(np.float32), np.concatenate(ys).astype(np.int8), np.concatenate(ws)


# ------------------------------------------------------------------ model
def logit(p): p = np.clip(p, 1e-7, 1 - 1e-7); return np.log(p / (1 - p))


class Hazard:
    def __init__(self, kind, cols=SEL21): self.kind, self.cols = kind, cols

    def fit(self, c, gene_ok):
        fit_end = c - 3; train = range(WARMUP, fit_end)
        if self.kind in ('constant', 'class'):
            x, y, w = person_period(range(WARMUP, c), c, G['class_'], gene_ok)
            self.g = float(np.average(y, weights=w)); self.rates = {}
            for k in range(5):
                t = x[:, k] == 1; self.rates[k] = (float((w[t] * y[t]).sum()) + 500 * self.g) / (float(w[t].sum()) + 500)
            return self
        x, y, w = person_period(train, fit_end, self.cols, gene_ok); w = w * len(w) / w.sum(); self.scaler = None
        if self.kind == 'logistic':
            self.scaler = StandardScaler().fit(x, sample_weight=w)
            self.m = LogisticRegression(C=.05, max_iter=500).fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            self.m = HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=7, min_samples_leaf=150, l2_regularization=30,
                                                    learning_rate=.05, early_stopping=False, random_state=42).fit(x, y, sample_weight=w)
        self.train_rows, self.train_events = len(y), int(y.sum()); del x, y, w
        cx, cy, cw = person_period(range(fit_end, c), c, self.cols, gene_ok)
        self.cal = LogisticRegression(C=100, max_iter=300).fit(logit(self.raw(cx))[:, None], cy, sample_weight=cw * len(cw) / cw.sum())
        return self

    def raw(self, x): return self.m.predict_proba(self.scaler.transform(x) if self.scaler is not None else x)[:, 1]

    def hazards(self, x):
        if self.kind in ('constant', 'class'):
            cls = x[:, idx(G['class_'])].argmax(1)
            h = np.full(len(x), self.g) if self.kind == 'constant' else np.array([self.rates[k] for k in range(5)])[cls]
            return np.repeat(h[:, None], MAX_MONTHS, 1)
        xi = x[:, idx(self.cols)]
        return np.column_stack([self.cal.predict_proba(logit(self.raw(np.column_stack([xi, np.full(len(xi), s, np.float32)])))[:, None])[:, 1]
                                for s in range(1, MAX_MONTHS + 1)])


# ------------------------------------------------------------------ metrics
def outcome(data, rows, origin, cutoff):
    d, e = data.followup(rows, origin, cutoff)
    occ = e & (d <= 3); known = occ | (d >= 3)
    return d, e, occ, known


def metrics(d, e, occ, known, cum):
    keep = d > 0; out = dict(n=int(keep.sum()), events_3m=int(occ.sum()), base_rate_3m=float(occ[known].mean()))
    out['c_uno'] = uno_c(d[keep], e[keep], cum[keep, -1], tau=MAX_MONTHS)
    s3 = cum[:, 2]; out.update(weighted_metrics(s3, occ, known, np.ones(len(s3))))
    return out


def gain(bw, bpos, frac):
    """Changes caught when reviewing the top `frac` of weight, highest score first.
    Tied scores form one block; a block cut by the boundary counts pro rata
    (its expected share under a random order within the tie)."""
    x = np.r_[0, np.cumsum(bw)]; y = np.r_[0, np.cumsum(bpos)]
    return np.interp(np.asarray(frac) * x[-1], x, y)


def weighted_metrics(score, occ, known, w):
    """AUC, AP (as lift) and top-5% catch with per-row integer weights (gene-cluster bootstrap)."""
    order = np.argsort(-score, kind='stable'); sw = w[order]; so = occ[order]; sk = known[order]
    pos = sw * so; neg = sw * (sk & ~so)
    P, N = pos.sum(), neg.sum()
    if P == 0 or N == 0: return dict(auc_3m=None, ap_3m=None, lift_3m=None, recall_top5_3m=None)
    # Tied scores form one block, as in scikit-learn: AUC counts tied pairs as 0.5,
    # AP takes precision at the end of each distinct-score block.
    ss = score[order]; last = np.r_[ss[1:] != ss[:-1], True]; block = np.cumsum(np.r_[True, last[:-1]]) - 1
    bpos = np.bincount(block, pos); bneg = np.bincount(block, neg)
    neg_below = N - np.cumsum(bneg)
    auc = float((bpos * (neg_below + 0.5 * bneg)).sum() / (P * N))
    tp = np.cumsum(bpos); fp = np.cumsum(bneg); prec = tp / np.maximum(tp + fp, 1e-12)
    ap = float((prec * bpos).sum() / P); base = P / (P + N)
    recall = float(gain(np.bincount(block, sw), bpos, 0.05) / P)
    return dict(auc_3m=auc, ap_3m=ap, lift_3m=ap / base, recall_top5_3m=recall)


# ------------------------------------------------------------------ gene sets
def dev_genes(data):
    path = BUILD / 'dev_genes.json'
    if path.exists(): return set(json.loads(path.read_text())['genes'])
    counts = pd.Series(data.gene).value_counts(); counts = counts[counts.index > 0]
    rng = np.random.default_rng(2026); fixed = {672, 675, 7157}
    deciles = pd.qcut(counts.rank(method='first'), 10, labels=False)
    chosen = set(fixed)
    for dcl in range(10):
        pool = [g for g in counts.index[deciles == dcl] if g not in fixed]
        chosen.update(rng.choice(pool, size=int(round(0.10 * len(pool))), replace=False).tolist())
    info = dict(genes=sorted(int(g) for g in chosen), n_genes=len(chosen), of_total=int(len(counts)),
                variants=int(counts[list(chosen)].sum()), of_variants=int(counts.sum()), seed=2026,
                rule='BRCA1, BRCA2, TP53 plus a random 10% of genes within each decile of variant count')
    path.write_text(json.dumps(info)); print(json.dumps({k: v for k, v in info.items() if k != 'genes'}), flush=True)
    return set(info['genes'])


# ------------------------------------------------------------------ runs
def evaluate_methods(data, methods, tests, cutoff, train_ok, test_ok, label, save=True):
    """Fit each method at each test month on train_ok genes; score test_ok genes."""
    results = []
    for c in tests:
        rows, x = data.matrix(c); ok = test_ok[rows]; rows, x = rows[ok], x[ok]
        d, e, occ, known = outcome(data, rows, c, cutoff)
        for name, kind, cols in methods:
            t = time.time(); m = Hazard(kind, cols).fit(c, train_ok)
            cum = 1 - np.cumprod(1 - m.hazards(x), axis=1)
            r = dict(experiment=label, method=name, origin=c, seconds=round(time.time() - t, 1), **metrics(d, e, occ, known, cum))
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}), flush=True); results.append(r)
            if save:
                (REPORTS / 'scores').mkdir(exist_ok=True)
                np.save(REPORTS / 'scores' / f'{label}__{name.replace(" ", "_")}__{c:02d}.npy',
                        np.column_stack([rows, cum[:, 2], cum[:, 5], occ, known, d, e]).astype(np.float64))
    return results


def summarise(results, path):
    df = pd.DataFrame(results)
    s = df.groupby('method', sort=False)[['c_uno', 'auc_3m', 'lift_3m', 'recall_top5_3m', 'base_rate_3m']].mean()
    s['events_3m'] = df.groupby('method', sort=False).events_3m.sum(); s['seconds'] = df.groupby('method', sort=False).seconds.sum()
    print(s.round(4).to_string(), flush=True)
    path.write_text(json.dumps(dict(per_origin=results, mean=s.reset_index().to_dict('records')), indent=1))
    return s


HISTORY_WINDOWS = [0, 6, 12, 24]


def choose_window():
    """Pre-declared rule (set before any run): among windows of 6, 12 and 24 months,
    take the one with the highest development top-5% catch for the 21-feature model;
    within 0.5 points, prefer the higher C-index. Uncapped (0) is shown for reference only."""
    m = [r for r in json.loads((REPORTS / 'dev_history_window.json').read_text())['mean'] if not r['method'].endswith('none')]
    best = max(r['recall_top5_3m'] for r in m); close = [r for r in m if r['recall_top5_3m'] >= best - 0.005]
    pick = max(close, key=lambda r: r['c_uno']); k = int(pick['method'].rsplit(' ', 1)[1])
    (REPORTS / 'history_window_decision.json').write_text(json.dumps(dict(window=k, picked=pick, rule=choose_window.__doc__.strip()), indent=1))
    print('history window', k, flush=True); return k


def selected_features():
    """Pre-declared rule: add the variant facts only if, on development data, they raise
    BOTH the mean C-index and the mean top-5% catch of the 21-feature model."""
    f = REPORTS / 'dev_variant_facts.json'
    if not f.exists(): raise SystemExit('Run the development variant-facts experiment first')
    m = {r['method']: r for r in json.loads(f.read_text())['mean']}
    a, b = m['boosted 21'], m['boosted 21 + variant facts']
    add = b['c_uno'] > a['c_uno'] and b['recall_top5_3m'] > a['recall_top5_3m']
    decision = dict(add_variant_facts=bool(add), base=a, with_facts=b, rule=selected_features.__doc__.strip())
    (REPORTS / 'feature_decision.json').write_text(json.dumps(decision, indent=1))
    return (SEL21 + G['variant'] if add else SEL21), ('boosted 21 + variant facts' if add else 'boosted 21')


def gene_folds(data, eval_genes, k=5):
    genes = np.array(sorted(eval_genes)); rng = np.random.default_rng(7); rng.shuffle(genes)
    return [set(genes[i::k].tolist()) for i in range(k)]


def main():
    cmd = sys.argv[1]; data = Data()
    if cmd == 'cache': return build_cache(data)
    devset = dev_genes(data); in_dev = np.isin(data.gene, list(devset)) & (data.gene > 0); in_eval = (data.gene > 0) if EVAL_ALL else (~in_dev & (data.gene > 0))
    if cmd == 'devgenes': return
    name = sys.argv[2]
    if cmd == 'dev':
        methods = {'baselines': [('constant', 'constant', []), ('class rate', 'class', []), ('logistic 21', 'logistic', SEL21),
                                 ('boosted 35', 'boosted', FULL35), ('boosted 21', 'boosted', SEL21)],
                   'variant_facts': [('boosted 21', 'boosted', SEL21), ('boosted 21 + variant facts', 'boosted', SEL21 + G['variant'])],
                   'sampling': [('boosted 21', 'boosted', SEL21)], 'history_window': []}[name]
        if name == 'history_window':  # choose the window on development data only
            global HIST_WINDOW; res = []
            for k in HISTORY_WINDOWS:
                HIST_WINDOW = k
                r = evaluate_methods(data, [(f'boosted 21, window {k or "none"}', 'boosted', SEL21)], DEV_TEST, DEV_CUTOFF, in_dev, in_dev, 'dev_hw', save=False)
                for x in r: x.update(window=k)
                res += r
            summarise(res, REPORTS / 'dev_history_window.json'); return choose_window()
        res = evaluate_methods(data, methods, DEV_TEST, DEV_CUTOFF, in_dev, in_dev, f'dev_{name}', save=False)
        return summarise(res, REPORTS / f'dev_{name}.json')
    cols, label = selected_features(); short = label.replace('boosted ', '')
    if name == 'table1':
        methods = [('constant', 'constant', []), ('class rate', 'class', []), (f'logistic {short}', 'logistic', cols),
                   ('boosted 35', 'boosted', FULL35), (label, 'boosted', cols)]
        res = evaluate_methods(data, methods, FINAL_TEST, LAST, in_eval, in_eval, 'final_table1')
    elif name == 'ablation':
        groups = ['class_', 'snapshot', 'history'] + (['variant'] if cols != SEL21 else [])
        methods = [(f'without {g.rstrip("_")}', 'boosted', [c for c in cols if c not in G[g]]) for g in groups]
        res = evaluate_methods(data, methods, FINAL_TEST, LAST, in_eval, in_eval, 'final_ablation', save=False)
    elif name == 'unseen':
        res = []; folds = gene_folds(data, set(np.unique(data.gene[in_eval]).tolist()))
        for i, fold in enumerate(folds):
            in_fold = np.isin(data.gene, list(fold))
            for mode, train in (('seen', in_eval), ('unseen', in_eval & ~in_fold)):
                r = evaluate_methods(data, [(f'fold{i} {mode}', 'boosted', cols)], UNSEEN_TEST, LAST, train, in_fold, 'final_unseen', save=False)
                for x in r: x.update(fold=i, mode=mode)
                res += r
    else:
        raise SystemExit(f'unknown final experiment {name}')
    summarise(res, REPORTS / f'final_{name}.json')


if __name__ == '__main__':
    main()
