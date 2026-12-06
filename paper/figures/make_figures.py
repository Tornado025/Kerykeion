"""Figures for the paper, sized for the IEEE two-column template.

Single-column figures are 3.5 in wide; full-width figures are 7.16 in wide.
Text is serif at 8 pt to match the body.

Usage:
  python make_figures.py prepare   # copy result files into data/ and compute the gain curves
                                   # (needs the external drive and the research virtualenv)
  python make_figures.py           # draw all figures from data/ (needs matplotlib only)
"""
import json, os, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent; DATA = HERE / 'data'; DATA.mkdir(exist_ok=True)
REPO = HERE.parent.parent
REPORTS = Path(os.environ.get('ALLGENES_DATA', '/Volumes/SamsungSSD/kerykeion-allgenes')) / 'reports_all'

# Colours: validated categorical slots (light mode), plus text inks and a neutral.
BLUE, ORANGE, AQUA, VIOLET = '#2a6fdb', '#e8702a', '#1a9e77', '#7a5ae0'
INK, INK2, GRID, NEUTRAL = '#1a1a1a', '#5f5f5f', '#e6e6e6', '#b5b5b5'
ONE, TWO = 3.5, 7.16

plt.rcParams.update({
    'font.family': 'serif', 'font.serif': ['Times New Roman', 'Times', 'DejaVu Serif'], 'mathtext.fontset': 'stix',
    'font.size': 8, 'axes.titlesize': 8, 'axes.labelsize': 8, 'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5,
    'legend.fontsize': 7.5, 'axes.edgecolor': '#9a9a9a', 'axes.linewidth': 0.6, 'axes.labelcolor': INK,
    'xtick.color': INK2, 'ytick.color': INK2, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
    'grid.linewidth': 0.5, 'axes.axisbelow': True, 'legend.frameon': False, 'savefig.dpi': 600,
    'pdf.fonttype': 42, 'ps.fonttype': 42})


def save(fig, name):
    for ext in ('pdf', 'png'): fig.savefig(HERE / f'{name}.{ext}', bbox_inches='tight', pad_inches=0.02)
    plt.close(fig); print('saved', name)


def load(name): return json.loads((DATA / name).read_text())


# ------------------------------------------------------------------ data
def prepare():
    """Copy the small result files and compute the mean gain curves from the saved scores."""
    sys.path.insert(0, str(REPO / 'research/allgenes'))
    os.environ.setdefault('ALLGENES_REPORTS', 'reports_all'); os.environ.setdefault('ALLGENES_EVAL', 'all')
    import train_all as T
    for f in ('explain.json', 'breakdown.json', 'final_table1.json', 'final_ablation.json', 'final_unseen.json'):
        (DATA / f).write_text((REPORTS / f).read_text())
    (DATA / 'shap_ablation.json').write_text((REPORTS / 'figures/fig4_values.json').read_text())
    (DATA / 'monthly_change_rates.json').write_text((REPO / 'research/allgenes/results/monthly_change_rates.json').read_text())
    methods = [m['method'] for m in json.loads((REPORTS / 'final_table1.json').read_text())['mean']]
    grid = np.linspace(0, 1, 401); out = dict(grid=grid.tolist())
    for m in methods:
        curves = []
        for c in T.FINAL_TEST:
            z = np.load(REPORTS / 'scores' / f'final_table1__{m.replace(" ", "_")}__{c:02d}.npy')
            _, block = np.unique(-z[:, 1], return_inverse=True); hit = np.bincount(block, (z[:, 3] > 0).astype(float))
            curves.append(T.gain(np.bincount(block), hit, grid) / max(1, hit.sum()))
        out[m] = np.mean(curves, 0).tolist(); print(m, round(100 * np.interp(0.05, grid, out[m]), 1))
    (DATA / 'gain_curves.json').write_text(json.dumps(out))


# ------------------------------------------------------------------ Fig. 1: system overview
def box(ax, x, y, w, h, title, body, face='#f3f6fb', edge='#9db4d9'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.06', fc=face, ec=edge, lw=0.8))
    ax.text(x + w / 2, y + h - 0.10, title, ha='center', va='top', fontsize=8, fontweight='bold', color=INK, linespacing=1.1)
    ax.text(x + w / 2, y + h - 0.47, body, ha='center', va='top', fontsize=7, color=INK2, linespacing=1.25)


def arrow(ax, x0, x1, y):
    ax.annotate('', (x1, y), (x0, y), arrowprops=dict(arrowstyle='-|>', color='#6b6b6b', lw=0.9, shrinkA=0, shrinkB=0, mutation_scale=8))


def fig1():
    fig = plt.figure(figsize=(TWO, 2.1)); ax = fig.add_axes([0, 0.42, 1, 0.58]); ax.set_axis_off()
    ax.set_xlim(0, 12); ax.set_ylim(0, 1.08)
    steps = [('ClinVar\nreleases', '48 monthly releases\nJan 2023 – Dec 2026\nvariant + submission\nsummaries'),
             ('Reduction\n', 'GRCh38 only\nfree text removed\nconsequence derived\n≈140 MB per release'),
             ('Point-in-time\narchive', 'variants, submitters\nversioned submissions\nmonthly states\nchange events'),
             ('Features\nat month c', 'label, evidence,\n6-month history,\nvariant facts\n(35 in total)'),
             ('Survival\nmodel', 'discrete-time,\ngradient-boosted;\nP(change ≤ 3 months)'),
             ('Review\nqueue', 'variants ranked by\nrisk of change;\nfiltered by gene\nin the web app')]
    w, gap, h, y = 1.62, 0.43, 1.0, 0.04
    for i, (t, b) in enumerate(steps):
        x = 0.06 + i * (w + gap)
        face, edge = (('#fdf1e8', '#eab08a') if i == len(steps) - 1 else ('#f3f6fb', '#9db4d9'))
        box(ax, x, y, w, h, t, b, face, edge)
        if i < len(steps) - 1: arrow(ax, x + w + 0.05, x + w + gap - 0.05, y + h / 2)

    # Rolling schedule for one test month c.
    tx = fig.add_axes([0.07, 0.0, 0.88, 0.32]); tx.set_axis_off(); tx.set_xlim(-12.5, 7.5); tx.set_ylim(-0.9, 1.25)
    segs = [(-12, -4, BLUE, 'train: prediction months ≤ c−4 (outcomes complete by c−3)'),
            (-3, -1, AQUA, 'calibrate'), (0, 0, ORANGE, 'predict'), (1, 6, NEUTRAL, 'follow-up (outcome)')]
    for a, b, col, lab in segs:
        tx.add_patch(plt.Rectangle((a - 0.45, 0.15), b - a + 0.9, 0.45, fc=col, ec='white', lw=1.2))
        tx.text((a + b) / 2, 0.82, lab, ha='center', va='bottom', fontsize=7, color=INK)
    for k, lab in ((-12, '…'), (-4, 'c−4'), (-3, 'c−3'), (-1, 'c−1'), (0, 'c'), (1, 'c+1'), (6, 'c+6')):
        tx.text(k, -0.05, lab, ha='center', va='top', fontsize=7, color=INK2)
    tx.text(-12.5, -0.75, 'Rolling schedule, repeated for each test month c (January–September 2026)', fontsize=7, color=INK2, style='italic')
    save(fig, 'fig1_system')


# ------------------------------------------------------------------ Fig. 2: changes per release
def fig2():
    d = load('monthly_change_rates.json'); months = list(d['monthly_change_rate'])
    counts = np.array([d['monthly_change_rate'][m] * d['per_month_observed'][i + 1] for i, m in enumerate(months)])
    x = np.arange(len(months)); events = {'2023-02': 'bulk', '2024-03': 'bulk', '2025-03': 'bulk', '2026-10': 'bulk', '2023-04': 'relabel'}
    fig, ax = plt.subplots(figsize=(ONE, 1.95))
    ax.axvspan(x[months.index('2026-01')] - 0.5, x[-1] + 0.5, color='#f2f2f2', zorder=0, lw=0)
    ax.text(x[months.index('2026-01')] + 0.3, 1.3e5, 'test period', fontsize=7, color=INK2, va='top')
    cols = [ORANGE if m in events else BLUE for m in months]
    ax.bar(x, counts, width=0.72, color=cols, linewidth=0)
    ax.set_yscale('log'); ax.set_ylim(100, 1.5e5); ax.grid(axis='x', visible=False); ax.minorticks_off()
    ax.axhline(np.median(counts), color=INK2, lw=0.7, ls=(0, (3, 2)))
    for m, kind in events.items():
        i = months.index(m); lab = {'2023-02': 'Feb 2023', '2024-03': 'Mar 2024', '2025-03': 'Mar 2025', '2026-10': 'Oct 2026', '2023-04': 'Apr 2023'}[m]
        ha = 'left' if m in ('2023-02', '2023-04') else 'right' if m == '2026-10' else 'center'
        ax.text(i - (0.4 if ha == 'left' else -0.4 if ha == 'right' else 0), counts[i] * 1.15, lab, ha=ha, va='bottom', fontsize=6.5, color=INK)
    ticks = [months.index(f'{y}-01') if f'{y}-01' in months else -1 for y in (2023, 2024, 2025, 2026)]
    ax.set_xticks(ticks); ax.set_xticklabels(['2023', '2024', '2025', '2026']); ax.set_xlim(-1.3, len(months) - 0.2)
    ax.set_ylabel('Variants changing group')
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    ax.legend([Patch(color=BLUE), Patch(color=ORANGE), Line2D([], [], color=INK2, lw=0.7, ls=(0, (3, 2)))],
              ['release', 'bulk event', f'median ({np.median(counts):,.0f})'],
              loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=3, handlelength=1.2, columnspacing=1.0)
    save(fig, 'fig2_monthly_changes')


# ------------------------------------------------------------------ Fig. 3: gain curve
NAMES = {'constant': 'Random', 'class rate': 'Current group', 'logistic 21 + variant facts': 'Logistic regression',
         'boosted 35': 'Boosted, no variant features', 'boosted 21 + variant facts': 'Proposed'}


def fig3():
    g = load('gain_curves.json'); grid = 100 * np.array(g['grid'])
    style = {'constant': (NEUTRAL, (0, (3, 2)), 1.0), 'class rate': (ORANGE, '-', 1.2), 'logistic 21 + variant facts': (AQUA, '-', 1.2),
             'boosted 35': (VIOLET, '-', 1.2), 'boosted 21 + variant facts': (BLUE, '-', 2.0)}
    fig, ax = plt.subplots(figsize=(ONE, 2.45)); fig.subplots_adjust(left=0.13, right=0.66); ends = {}
    for m, (col, ls, lw) in style.items():
        y = 100 * np.array(g[m]); ax.plot(grid, y, color=col, ls=ls, lw=lw, solid_capstyle='round'); ends[m] = np.interp(25, grid, y)
    placed = []
    for m, v in sorted(ends.items(), key=lambda kv: kv[1]):
        y0 = v; v = max(v, placed[-1] + 8) if placed else v; placed.append(v)
        col, ls, lw = style[m]
        ax.plot([25, 25.5, 26.6], [y0, v, v], color=col, ls=ls, lw=min(lw, 1.2), clip_on=False, solid_capstyle='butt')
        ax.text(27.0, v, NAMES[m].replace(', no', ',\nno'), fontsize=7, linespacing=1.0, color=INK, va='center', fontweight='bold' if m.startswith('boosted 21') else 'normal')
    ax.axvline(5, color='#9a9a9a', lw=0.6)
    y5 = 100 * np.interp(5, grid, g['boosted 21 + variant facts'])
    ax.plot([5], [y5], 'o', ms=4, color=BLUE, mec='white', mew=0.8, zorder=4)
    ax.annotate(f'{y5:.1f}% at 5%', (5, y5), (0.8, 47), fontsize=7, color=INK, arrowprops=dict(arrowstyle='-', color='#9a9a9a', lw=0.5))
    ax.set_xlim(0, 25); ax.set_ylim(0, 100); ax.set_xticks([0, 5, 10, 15, 20, 25])
    ax.set_xlabel('Variants reviewed, highest risk first (%)'); ax.set_ylabel('Changes recovered within 3 months (%)')
    save(fig, 'fig3_gain_curve')


# ------------------------------------------------------------------ Fig. 4: by type of change
def fig4():
    e = load('explain.json'); b = load('breakdown.json')
    tr = {t['transition']: t for t in e['transition']}; ck = {t['change_kind']: t for t in e['change_kind']}
    rows = [('Becomes conflicting', ck['into conflicting']), ('Conflict → pathogenic', tr['C->P']),
            ('Conflict → uncertain', tr['C->V']), ('Conflict → benign', tr['C->B']),
            ('Uncertain → benign', tr['V->B']), ('Uncertain → pathogenic', tr['V->P']),
            ('Benign → uncertain', tr['B->V']), ('Pathogenic → uncertain', tr['P->V'])]
    fig = plt.figure(figsize=(ONE, 3.55))
    ax = fig.add_axes([0.38, 0.40, 0.60, 0.57]); n = len(rows); y = np.arange(n)[::-1]; h = 0.36
    share = [100 * r['share'] for _, r in rows]; rec = [100 * r['top5_catch'] for _, r in rows]
    ax.barh(y + h / 2 + 0.02, share, height=h, color=NEUTRAL, lw=0)
    ax.barh(y - h / 2 - 0.02, rec, height=h, color=BLUE, lw=0)
    for yi, s, r in zip(y, share, rec):
        ax.text(s + 1.2, yi + h / 2 + 0.02, f'{s:.1f}', va='center', fontsize=6.5, color=INK2)
        ax.text(r + 1.2, yi - h / 2 - 0.02, f'{r:.0f}', va='center', fontsize=6.5, color=INK)
    ax.set_yticks(y); ax.set_yticklabels([r for r, _ in rows]); ax.set_xlim(0, 110); ax.set_xticks([0, 25, 50, 75, 100])
    ax.grid(axis='y', visible=False); ax.set_xlabel('%'); ax.tick_params(axis='y', length=0)
    ax.set_title('(a) By type of change', loc='left', x=-0.6)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=NEUTRAL), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
              ['share of all changes', 'recall at 5%'], loc='lower right', handlelength=1, borderaxespad=0.2)

    bx = fig.add_axes([0.38, 0.06, 0.60, 0.19]); sub = b['submitters']
    labs = {'1': '1 submitter', '2-4': '2–4 submitters', '5+': '5+ submitters'}; yy = np.arange(len(sub))[::-1]
    vals = [100 * s['top5_catch'] for s in sub]
    bx.barh(yy, vals, height=0.55, color=BLUE, lw=0)
    for yi, v in zip(yy, vals): bx.text(v + 1.2, yi, f'{v:.0f}', va='center', fontsize=6.5, color=INK)
    bx.axvline(5, color=INK2, lw=0.6, ls=(0, (3, 2))); bx.text(6, yy[0] + 0.45, 'random', fontsize=6.5, color=INK2)
    bx.set_yticks(yy); bx.set_yticklabels([labs[s['group']] for s in sub]); bx.set_xlim(0, 110); bx.set_xticks([0, 25, 50, 75, 100])
    bx.grid(axis='y', visible=False); bx.set_xlabel('Recall at 5% (%)'); bx.tick_params(axis='y', length=0)
    bx.set_title('(b) By number of submitters', loc='left', x=-0.6)
    save(fig, 'fig4_change_types')


# ------------------------------------------------------------------ Fig. 5: what drives the ranking
NICE = dict(class_P='label: pathogenic', class_V='label: uncertain', class_B='label: benign', class_C='label: conflicting',
            stars='review stars', submitters='submitters', assertions='submissions', n_p='pathogenic calls', n_vus='uncertain calls',
            n_b='benign calls', pathogenic_share='share pathogenic', uncertain_share='share uncertain', benign_share='share benign',
            history_length='months observed', past_changes='past changes', releases_since_change='months since change',
            change_density='change rate', n_conditions='conditions', csq_missense='missense', csq_nonsense='nonsense',
            csq_frameshift='frameshift', csq_intronic_splice='intronic/splice', csq_synonymous='synonymous', csq_utr='UTR',
            type_snv='SNV')
GROUP = lambda f: ('label' if f.startswith('class_') else 'variant' if f.startswith(('csq_', 'type_')) or f == 'n_conditions'
                   else 'history' if f in ('history_length', 'past_changes', 'releases_since_change', 'change_density') else 'evidence')
GCOL = {'evidence': AQUA, 'variant': ORANGE, 'history': BLUE, 'label': VIOLET}


def fig5():
    v = load('shap_ablation.json'); abl = v['ablation']; shap = v['shap']
    order = [('without snapshot', 'evidence'), ('without variant', 'variant'), ('without history', 'history'), ('without class', 'label')]
    fig, axes = plt.subplots(1, 3, figsize=(TWO, 2.05), gridspec_kw=dict(width_ratios=[1, 1, 1.35], wspace=0.55))
    for ax, key, title, scale, fmt in ((axes[0], 'recall_top5_3m', '(a) Change in recall at 5% (points)', 100, '{:+.1f}'),
                                       (axes[1], 'c_uno', '(b) Change in C-index', 1, '{:+.3f}')):
        vals = [scale * abl[k][key] for k, _ in order]; y = np.arange(len(order))[::-1]
        ax.barh(y, vals, height=0.55, color=[GCOL[g] for _, g in order], lw=0)
        lim = max(abs(min(vals)), abs(max(vals))) * 1.55
        for yi, val in zip(y, vals):
            ax.text(val + (lim * 0.04 if val >= 0 else -lim * 0.04), yi, fmt.format(val).replace('-', '\u2212'), va='center', ha='left' if val >= 0 else 'right', fontsize=6.5, color=INK)
        ax.set_xlim(-lim, lim * 0.35); ax.axvline(0, color='#8a8a8a', lw=0.6); ax.grid(axis='y', visible=False)
        ax.set_yticks(y); ax.set_yticklabels([f'without {g}' for _, g in order] if ax is axes[0] else []); ax.tick_params(axis='y', length=0)
        ax.set_title(title, loc='left'); ax.xaxis.set_major_locator(plt.MaxNLocator(3))
    top = sorted(shap.items(), key=lambda kv: kv[1], reverse=True)[:10][::-1]
    ax = axes[2]; y = np.arange(len(top))
    ax.barh(y, [s for _, s in top], height=0.6, color=[GCOL[GROUP(f)] for f, _ in top], lw=0)
    ax.set_yticks(y); ax.set_yticklabels([NICE.get(f, f) for f, _ in top]); ax.tick_params(axis='y', length=0); ax.grid(axis='y', visible=False)
    ax.set_title('(c) Mean |SHAP| (log-odds)', loc='left'); ax.xaxis.set_major_locator(plt.MaxNLocator(3))
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=GCOL[g]) for g in ('evidence', 'variant', 'history', 'label')],
              ['evidence', 'variant', 'history', 'label'], loc='lower right', handlelength=1, borderaxespad=0.1)
    save(fig, 'fig5_drivers')


ALL = dict(fig1=fig1, fig2=fig2, fig3=fig3, fig4=fig4, fig5=fig5)
if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['prepare']: prepare()
    else:
        for name in args or list(ALL): ALL[name]()
