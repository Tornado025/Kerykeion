"""Table 1 and Figures 1-5 for the paper, from the final-run outputs.

All numbers come from the final runs (evaluation genes, 2026 test months).
95% intervals: paired gene-cluster bootstrap (genes resampled with replacement,
the same draw for every method and month), 200 replicates.

Usage: python figures.py [table1 fig1 fig2 fig3 fig4 fig5 captions]  (default: all)
"""
import json, sys, warnings
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import train_all as T
from fastc import censor_km

warnings.filterwarnings('ignore')
FIG = T.REPORTS / 'figures'; FIG.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, AQUA, VIOLET, GRAY, INK, INK2 = '#257de0', '#f47230', '#00b894', '#6a4ce2', '#9a9a9a', '#191919', '#666666'
plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Helvetica Neue', 'Helvetica', 'Arial', 'DejaVu Sans'],
                     'font.size': 9, 'axes.edgecolor': '#bbbbbb', 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#ececec',
                     'grid.linewidth': 0.6, 'axes.axisbelow': True, 'legend.frameon': False, 'savefig.dpi': 300})
MONTH = lambda i: pd.Timestamp('2023-01-01') + pd.DateOffset(months=i - 1)


# Plain-language feature names for figures.
NICE = dict(class_P='label: pathogenic', class_V='label: uncertain', class_B='label: benign', class_C='label: conflicting',
            class_O='label: other', stars='review stars', submitters='number of submitters', assertions='number of submissions',
            n_p='pathogenic submissions', n_vus='uncertain submissions', n_b='benign submissions',
            pathogenic_share='share pathogenic', uncertain_share='share uncertain', benign_share='share benign',
            assertions_per_submitter='submissions per submitter', log_assertions='submissions (log)', log_submitters='submitters (log)',
            history_length='months in ClinVar', past_changes='past label changes', releases_since_change='months since last change',
            change_density='change rate so far', n_conditions='number of conditions',
            csq_missense='missense', csq_nonsense='nonsense', csq_frameshift='frameshift', csq_intronic_splice='intronic or splice',
            csq_synonymous='synonymous', csq_inframe_indel='in-frame indel', csq_utr='UTR', csq_other='other consequence',
            type_snv='single-nucleotide variant', type_deletion='deletion', type_duplication='duplication',
            type_insertion='insertion', type_other='other variant type')
# Plain-language method names for the table and figures.
SHOW = {'constant': 'No skill (constant)', 'class rate': 'Current label only', 'logistic 21 + variant facts': 'Logistic regression',
        'logistic 21': 'Logistic regression', 'boosted 35': 'Boosted, 35 features (no variant facts)',
        'boosted 21 + variant facts': 'Final model', 'boosted 21': 'Final model'}


def save(fig, name):
    for ext in ('png', 'pdf'): fig.savefig(FIG / f'{name}.{ext}', bbox_inches='tight')
    plt.close(fig); print('saved', name, flush=True)


def table1_methods():
    res = json.loads((T.REPORTS / 'final_table1.json').read_text())
    return [m['method'] for m in res['mean']]


def load_scores(label, method, c):
    z = np.load(T.REPORTS / 'scores' / f'{label}__{method.replace(" ", "_")}__{c:02d}.npy')
    return dict(rows=z[:, 0].astype(np.int64), s3=z[:, 1], s6=z[:, 2], occ=z[:, 3] > 0, known=z[:, 4] > 0, d=z[:, 5].astype(int), e=z[:, 6] > 0)


# ------------------------------------------------------------------ bootstrap
class Prepared:
    """Per (method, month): orderings fixed once, so each bootstrap replicate is O(n)."""
    def __init__(self, s, gene_index):
        self.g = gene_index
        order = np.argsort(-s['s3'], kind='stable'); ss = s['s3'][order]
        self.order, self.occ, self.known = order, s['occ'][order], s['known'][order]
        last = np.r_[ss[1:] != ss[:-1], True]; self.block = np.cumsum(np.r_[True, last[:-1]]) - 1
        keep = s['d'] > 0; d, e, r = s['d'][keep], s['e'][keep], s['s6'][keep]; self.keep = np.flatnonzero(keep)
        self.G = censor_km(d, e, int(d.max())); self.parts = []
        for k in range(1, int(min(6, d.max())) + 1):
            evi = np.flatnonzero(e & (d == k)); later = np.flatnonzero(d > k)
            if not len(evi) or not len(later) or self.G[k] <= 0: continue
            lo = later[np.argsort(r[later], kind='stable')]; lr = r[lo]
            below = np.searchsorted(lr, r[evi], 'left'); right = np.searchsorted(lr, r[evi], 'right')
            self.parts.append((k, evi, lo, below, right))

    def metrics(self, w):
        sw = w[self.order]; pos = sw * self.occ; neg = sw * (self.known & ~self.occ); P, N = pos.sum(), neg.sum()
        bpos = np.bincount(self.block, pos); bneg = np.bincount(self.block, neg)
        auc = float((bpos * (N - np.cumsum(bneg) + 0.5 * bneg)).sum() / (P * N))
        tp = np.cumsum(bpos); fp = np.cumsum(bneg); ap = float((tp / np.maximum(tp + fp, 1e-12) * bpos).sum() / P)
        recall = float(T.gain(np.bincount(self.block, sw), bpos, 0.05) / P)
        wk = w[self.keep]; num = den = 0.0
        for k, evi, lo, below, right in self.parts:
            cl = np.r_[0, np.cumsum(wk[lo])]; we = wk[evi]
            num += (we * (cl[below] + 0.5 * (cl[right] - cl[below]))).sum() / self.G[k] ** 2
            den += we.sum() * cl[-1] / self.G[k] ** 2
        return dict(c_uno=num / den, auc_3m=auc, lift_3m=ap / (P / (P + N)), recall_top5_3m=recall)


def table1(reps=200):
    data = T.Data(); methods = table1_methods(); rng = np.random.default_rng(11)
    held_out = set() if T.EVAL_ALL else T.dev_genes(data)
    genes = np.unique(data.gene[np.isin(data.gene, list(set(np.unique(data.gene)) - held_out)) & (data.gene > 0)])
    draws = [np.bincount(rng.integers(0, len(genes), len(genes)), minlength=len(genes)).astype(float) for _ in range(reps)]
    gidx = pd.Series(np.arange(len(genes)), index=genes)
    rows = []
    for method in methods:
        point, boot = [], np.zeros((reps, 4))
        for c in T.FINAL_TEST:
            s = load_scores('final_table1', method, c); gi = gidx.reindex(data.gene[s['rows']]).values
            p = Prepared(s, gi); point.append(p.metrics(np.ones(len(gi))))
            for b, dw in enumerate(draws): boot[b] += np.array(list(p.metrics(dw[gi]).values())) / len(T.FINAL_TEST)
        mean = pd.DataFrame(point).mean()
        r = dict(method=method)
        for j, k in enumerate(['c_uno', 'auc_3m', 'lift_3m', 'recall_top5_3m']):
            lo, hi = np.percentile(boot[:, j], [2.5, 97.5]); r[k] = float(mean[k]); r[k + '_lo'] = float(lo); r[k + '_hi'] = float(hi)
        rows.append(r); print(json.dumps(r), flush=True)
    df = pd.DataFrame(rows); df.to_csv(FIG / 'table1.csv', index=False)
    fmt = lambda r, k, f: f"{r[k]:{f}} ({r[k + '_lo']:{f}}–{r[k + '_hi']:{f}})"
    lines = ['| Method | C-index (Uno) | AUC, 3 months | Lift over random, 3 months | Changes caught in top 5% |', '|---|---|---|---|---|']
    for _, r in df.iterrows():
        lines.append(f"| {SHOW.get(r.method, r.method)} | {fmt(r, 'c_uno', '.3f')} | {fmt(r, 'auc_3m', '.3f')} | {fmt(r, 'lift_3m', '.1f')}× | "
                     f"{r.recall_top5_3m:.1%} ({r.recall_top5_3m_lo:.1%}–{r.recall_top5_3m_hi:.1%}) |")
    (FIG / 'table1.md').write_text('\n'.join(lines) + '\n'); print('\n'.join(lines))


# ------------------------------------------------------------------ figure 1
def fig1():
    data = T.Data(); info = json.loads((T.BUILD / 'dev_genes.json').read_text())
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    c = 37; fit_end = c - 3
    bars = [('Development (internal only)', 25, 36, '#d9d9d9', 'test months Jan–Sep 2025, outcomes to Dec 2025'),
            ('Training prediction months', T.WARMUP, fit_end - 1, BLUE, 'outcomes cut 3 months before the test month'),
            ('Calibration', fit_end, c - 1, AQUA, 'Platt rescaling on the last 3 months'),
            ('Test month and 6-month follow-up', c, c + 6, ORANGE, 'repeated for every test month, Jan–Sep 2026')]
    for y, (name, a, b, col, note) in enumerate(reversed(bars)):
        ax.barh(y, (MONTH(b) - MONTH(a)).days + 28, left=MONTH(a), height=0.5, color=col, edgecolor='white', linewidth=2)
        ax.text(MONTH(a), y + 0.38, name, fontsize=8, color=INK, va='bottom'); ax.text(MONTH(b) + pd.Timedelta(days=40), y, note, fontsize=7, color=INK2, va='center')
    ax.set_yticks([]); ax.set_ylim(-0.6, len(bars) - 0.1); ax.spines['left'].set_visible(False); ax.grid(axis='y', visible=False)
    ax.set_xlim(MONTH(1), MONTH(48) + pd.Timedelta(days=500))
    ax.set_title(f"{len(data.ids):,} variants in {info['of_total']:,} genes; development set {info['n_genes']:,} genes "
                 f"({info['variants'] / info['of_variants']:.0%} of variants) excluded from all results", fontsize=8, color=INK2, loc='left')
    save(fig, 'fig1_study_design')


# ------------------------------------------------------------------ figure 2
def fig2():
    data = T.Data(); dev = set() if T.EVAL_ALL else T.dev_genes(data); ok = ~np.isin(data.gene, list(dev)) & (data.gene > 0)
    fig, ax = plt.subplots(figsize=(4.2, 3.2)); names = {0: 'Pathogenic', 1: 'Uncertain', 2: 'Benign', 3: 'Conflicting'}
    colors = {1: BLUE, 3: ORANGE, 2: AQUA, 0: VIOLET}; summary = {}
    for g in (1, 3, 2, 0):
        at = np.zeros(7); ev = np.zeros(7)
        for c in T.FINAL_TEST:
            rows = np.flatnonzero(ok & (data.states[:, c] == g)); d, e = data.followup(rows, c, T.LAST)
            for k in range(1, 7): at[k] += (d >= k).sum(); ev[k] += (e & (d == k)).sum()
        s = np.cumprod(1 - np.divide(ev[1:], at[1:], out=np.zeros(6), where=at[1:] > 0)); cum = 100 * (1 - np.r_[1, s])
        ax.step(range(7), cum, where='post', color=colors[g], linewidth=2)
        ax.text(6.1, cum[-1], f'{names[g]} {cum[-1]:.2f}%', color=INK, fontsize=8, va='center'); summary[names[g]] = cum.tolist()
    ax.set_xlabel('Months after prediction'); ax.set_ylabel('Variants whose group changed (%)'); ax.set_xlim(0, 7.8); ax.set_xticks(range(7))
    save(fig, 'fig2_change_curves'); (FIG / 'fig2_values.json').write_text(json.dumps(summary, indent=1))


# ------------------------------------------------------------------ figure 3
def fig3():
    methods = table1_methods(); grid = np.linspace(0, 1, 1001)
    style = {methods[0]: (GRAY, '--'), methods[1]: (ORANGE, '-'), methods[2]: (AQUA, '-'), methods[3]: (VIOLET, '-'), methods[4]: (BLUE, '-')}
    fig, ax = plt.subplots(figsize=(4.6, 3.4)); out = {}; ends = {}
    for m in methods:
        curves = []
        for c in T.FINAL_TEST:
            s = load_scores('final_table1', m, c); _, block = np.unique(-s['s3'], return_inverse=True)
            hit = np.bincount(block, s['occ'].astype(float)); curves.append(T.gain(np.bincount(block), hit, grid) / max(1, hit.sum()))
        y = 100 * np.mean(curves, 0); col, ls = style[m]; out[m] = float(np.interp(0.05, grid, y))
        ax.plot(100 * grid, y, color=col, linestyle=ls, linewidth=2 if m == methods[-1] else 1.4)
        ends[m] = float(np.interp(0.25, grid, y))
    # End labels, nudged apart so lines that finish close together stay readable.
    placed = []
    for m, yv in sorted(ends.items(), key=lambda kv: kv[1]):
        yv = max(yv, placed[-1] + 4.5) if placed else yv; placed.append(yv)
        ax.text(25.5, yv, SHOW.get(m, m), color=INK, fontsize=7.5, va='center')
    ax.axvline(5, color='#cccccc', linewidth=1); ax.text(5.4, 2, 'review top 5%', color=INK2, fontsize=7)
    ax.set_xlim(0, 25); ax.set_ylim(0, 100); ax.set_xlabel('Variants reviewed, highest risk first (%)'); ax.set_ylabel('Changes caught within 3 months (%)')
    save(fig, 'fig3_gain_curve'); (FIG / 'fig3_values.json').write_text(json.dumps(out, indent=1))


# ------------------------------------------------------------------ figure 4
def fig4(sample=60000):
    import shap
    base = {r['method']: r for r in json.loads((T.REPORTS / 'final_table1.json').read_text())['mean']}[table1_methods()[-1]]
    abl = json.loads((T.REPORTS / 'final_ablation.json').read_text())['mean']
    data = T.Data(); dev = set() if T.EVAL_ALL else T.dev_genes(data); ok = ~np.isin(data.gene, list(dev)) & (data.gene > 0)
    cols, label = T.selected_features(); c = T.FINAL_TEST[-1]
    m = T.Hazard('boosted', cols).fit(c, ok); rows, x = data.matrix(c); x = x[ok[rows]]
    rng = np.random.default_rng(3); pick = rng.choice(len(x), min(sample, len(x)), replace=False)
    X = np.column_stack([x[pick][:, T.idx(cols)], np.ones(len(pick), np.float32)])
    sv = shap.TreeExplainer(m.m).shap_values(X); imp = pd.Series(np.abs(sv).mean(0), index=cols + ['months_ahead']).drop('months_ahead')
    group_of = {f: g for g, fs in T.G.items() for f in fs}; gcol = {'class_': VIOLET, 'snapshot': AQUA, 'history': BLUE, 'variant': ORANGE}
    gname = {'class_': 'current label', 'snapshot': 'current evidence', 'history': 'change history', 'variant': 'variant facts'}
    top = imp.sort_values(ascending=True).tail(12)
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), gridspec_kw=dict(width_ratios=[1, 1, 1.3], wspace=0.15))
    names = [r['method'].replace('without ', '') for r in abl]
    for ax, key, title, scale in ((axes[0], 'recall_top5_3m', 'Change in top-5% catch (points)', 100), (axes[1], 'c_uno', 'Change in C-index', 1)):
        vals = [scale * (r[key] - base[key]) for r in abl]
        ax.barh(range(len(vals)), vals, color=[gcol.get(n if n in gcol else n + '_' if n + '_' in gcol else n, GRAY) for n in names], height=0.6)
        ax.set_yticks(range(len(vals))); ax.set_yticklabels([f'without {gname.get(n, gname.get(n + "_", n))}' for n in names])
        ax.axvline(0, color='#999999', linewidth=0.8); ax.set_title(title, fontsize=9, loc='left')
        ax.xaxis.set_major_locator(plt.MaxNLocator(4))
    axes[1].set_yticklabels([])
    # Room for the feature names between the C-index panel and the SHAP panel.
    p1, p2 = axes[1].get_position(), axes[2].get_position(); shift = 0.11
    axes[2].set_position([p2.x0 + shift, p2.y0, p2.width - shift, p2.height])
    axes[2].barh(range(len(top)), top.values, color=[gcol[group_of[f]] for f in top.index], height=0.6)
    axes[2].set_yticks(range(len(top))); axes[2].set_yticklabels([NICE.get(f, f.replace('_', ' ')) for f in top.index]); axes[2].set_title('Mean |SHAP| (log-odds)', fontsize=9, loc='left')
    handles = [plt.Rectangle((0, 0), 1, 1, color=gcol[g]) for g in gcol if any(group_of[f] == g for f in cols)]
    axes[2].legend(handles, [gname[g] for g in gcol if any(group_of[f] == g for f in cols)], loc='lower right', fontsize=7)
    save(fig, 'fig4_what_drives_predictions')
    (FIG / 'fig4_values.json').write_text(json.dumps(dict(ablation={r['method']: {k: r[k] - base[k] for k in ('c_uno', 'recall_top5_3m', 'lift_3m')} for r in abl},
                                                         shap=imp.sort_values(ascending=False).to_dict()), indent=1))


# ------------------------------------------------------------------ figure 5
def fig5():
    res = pd.DataFrame(json.loads((T.REPORTS / 'final_unseen.json').read_text())['per_origin'])
    per = res.groupby(['fold', 'mode'])[['recall_top5_3m', 'c_uno']].mean().unstack('mode')
    data = T.Data(); method = table1_methods()[-1]; by = {}
    for g, name in ((1, 'Uncertain'), (3, 'Conflicting'), (2, 'Benign'), (0, 'Pathogenic')):
        cs = []
        for c in T.FINAL_TEST:
            s = load_scores('final_table1', method, c); k = data.states[s['rows'], c] == g
            if (s['e'][k] & (s['d'][k] > 0)).sum() >= 5: cs.append(T.uno_c(s['d'][k][s['d'][k] > 0], s['e'][k][s['d'][k] > 0], s['s6'][k][s['d'][k] > 0]))
        by[name] = float(np.mean(cs)) if cs else None
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.0), gridspec_kw=dict(wspace=0.6))
    ax = axes[0]
    for f in per.index:
        a, b = 100 * per.loc[f, ('recall_top5_3m', 'seen')], 100 * per.loc[f, ('recall_top5_3m', 'unseen')]
        ax.plot([0, 1], [a, b], color='#c8c8c8', linewidth=1); ax.scatter([0, 1], [a, b], color=[BLUE, ORANGE], s=36, zorder=3, edgecolor='white', linewidth=1.5)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['genes seen\nin training', 'genes never\nseen']); ax.set_xlim(-0.4, 1.4)
    ax.set_ylabel('Changes caught in top 5% (%)'); ax.set_title('Five gene folds', fontsize=9, loc='left')
    ax = axes[1]; names = [n for n in by if by[n] is not None]
    ax.barh(range(len(names)), [by[n] for n in names], color=BLUE, height=0.55); ax.axvline(0.5, color='#999999', linewidth=0.8, linestyle='--')
    for i, n in enumerate(names): ax.text(by[n] + 0.01, i, f'{by[n]:.2f}', va='center', fontsize=8, color=INK)
    ax.set_yticks(range(len(names))); ax.set_yticklabels([f'starts {n.lower()}' for n in names]); ax.set_xlim(0.4, 1.0)
    ax.set_title('C-index within each starting label', fontsize=9, loc='left'); ax.text(0.505, -0.6, 'random', fontsize=7, color=INK2); ax.set_ylim(-0.85, len(names) - 0.45)
    save(fig, 'fig5_generalisation')
    (FIG / 'fig5_values.json').write_text(json.dumps(dict(folds=per.round(4).reset_index().to_json(), by_start=by), indent=1))


ALL = dict(table1=table1, fig1=fig1, fig2=fig2, fig3=fig3, fig4=fig4, fig5=fig5)
if __name__ == '__main__':
    for name in sys.argv[1:] or list(ALL): ALL[name]()
