"""Where the final model works and where it doesn't (secondary analysis).

For each group of variants: how many of that group's 3-month label changes
fall in the overall top 5% (one ranking over all variants, as a curator would
use it), the group's own change rate, and the C-index within the group.
Averaged over the 9 test months (Jan-Sep 2026). Reads saved scores only.
"""
import json, gzip
import numpy as np, pandas as pd
import train_all as T, build as b

OUT = T.REPORTS; METHOD = 'boosted_21_+_variant_facts'


def top5_share(score):
    """Expected inclusion of each row in the top 5% (ties shared pro rata)."""
    _, block = np.unique(-score, return_inverse=True); bw = np.bincount(block).astype(float)
    before = np.r_[0, np.cumsum(bw)[:-1]]; cap = 0.05 * len(score)
    return np.clip((cap - before) / bw, 0, 1)[block]


def label(v, cuts, names):
    return np.array(names)[np.searchsorted(cuts, v, side='right')]


def main():
    data = T.Data(); cols = T.COLUMNS; ci = {c: i for i, c in enumerate(cols)}
    sym = pd.read_csv(T.ROOT / 'monthly/variant_summary_2026-12.tsv.gz', sep='\t', usecols=['GeneID', 'GeneSymbol']) \
        .drop_duplicates('GeneID').set_index('GeneID').GeneSymbol
    frames = []
    for c in T.FINAL_TEST:
        a = np.load(OUT / f'scores/final_table1__{METHOD}__{c}.npy')
        rows = a[:, 0].astype(int); s3, s6, occ, d, e = a[:, 1], a[:, 2], a[:, 3].astype(bool), a[:, 5].astype(int), a[:, 6].astype(bool)
        all_rows, x = data.matrix(c); x = x[pd.Index(all_rows).get_indexer(rows)]
        g = data.gene[rows]; gsize = pd.Series(g).map(pd.Series(g).value_counts()).values
        cls = np.array(['pathogenic', 'uncertain', 'benign', 'conflicting'])[np.argmax(x[:, [ci[f'class_{k}'] for k in 'PVBC']], 1)]
        csq_cols = [k for k in cols if k.startswith('csq_')]; typ_cols = [k for k in cols if k.startswith('type_')]
        f = pd.DataFrame(dict(
            origin=c, top=top5_share(s3), occ=occ, d=d, e=e, s6=s6, gene=g,
            starting_label=cls,
            review_stars=x[:, ci['stars']].astype(int).astype(str),
            submitters=label(x[:, ci['submitters']], [1, 2, 5], ['0', '1', '2-4', '5+']),
            consequence=np.array([k[4:] for k in csq_cols])[np.argmax(x[:, [ci[k] for k in csq_cols]], 1)],
            variant_type=np.array([k[5:] for k in typ_cols])[np.argmax(x[:, [ci[k] for k in typ_cols]], 1)],
            gene_size=label(gsize, [100, 1000, 5000], ['<100 variants', '100-999', '1,000-4,999', '5,000+'])))
        frames.append(f)
    df = pd.concat(frames, ignore_index=True); out = {}
    for by in ['starting_label', 'review_stars', 'submitters', 'consequence', 'variant_type', 'gene_size']:
        rows = []
        for key, grp in df.groupby(by):
            per = []
            for c, o in grp.groupby('origin'):
                ev = o.occ.sum(); keep = o.d.values > 0
                cidx = T.uno_c(o.d.values[keep], o.e.values[keep], o.s6.values[keep]) if (o.e.values[keep]).sum() >= 5 else np.nan
                per.append(dict(n=len(o), changes=int(ev), caught=float((o.top * o.occ).sum()), in_top=float(o.top.sum()), c=cidx))
            p = pd.DataFrame(per)
            rows.append(dict(group=str(key), variants_per_month=int(p.n.mean()), changes_per_month=round(p.changes.mean(), 1),
                             change_rate_3m=round(p.changes.sum() / p.n.sum(), 5),
                             share_of_all_changes=None, top5_catch=round(p.caught.sum() / max(p.changes.sum(), 1), 3),
                             share_of_top5=None, c_index=round(float(np.nanmean(p.c)), 3) if p.c.notna().any() else None))
        t = pd.DataFrame(rows); tot = t.changes_per_month.sum()
        t['share_of_all_changes'] = (t.changes_per_month / tot).round(3)
        out[by] = t.sort_values('changes_per_month', ascending=False).to_dict('records')
    # Genes: pooled over the 9 months, genes with at least 50 changes.
    gg = df.groupby('gene').agg(variants=('occ', 'size'), changes=('occ', 'sum'), caught=('top', lambda s: 0))
    caught = (df.top * df.occ).groupby(df.gene).sum(); gg['caught'] = caught
    gg = gg[gg.changes >= 50].copy(); gg['top5_catch'] = (gg.caught / gg.changes).round(3)
    gg['symbol'] = [sym.get(int(k), str(k)) for k in gg.index]; gg['variants_per_month'] = (gg.variants / len(T.FINAL_TEST)).astype(int)
    gg = gg.sort_values('top5_catch', ascending=False)[['symbol', 'variants_per_month', 'changes', 'top5_catch']]
    out['genes_with_50plus_changes'] = dict(count=len(gg), median_top5_catch=float(gg.top5_catch.median()),
                                            best=gg.head(10).to_dict('records'), worst=gg.tail(10).to_dict('records'))
    (OUT / 'breakdown.json').write_text(json.dumps(out, indent=1, default=str))
    lines = ['# Where the final model works and where it doesn\'t', '',
             'Top-5% catch = share of the group\'s 3-month label changes that fall in the overall top 5% (one ranking over all variants). '
             'C-index is within the group. Averages over Jan-Sep 2026; development genes excluded.', '']
    for by, recs in out.items():
        if by.startswith('genes'): continue
        lines += [f'## By {by.replace("_", " ")}', '', '| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |', '|---|---|---|---|---|---|---|']
        lines += [f"| {r['group']} | {r['variants_per_month']:,} | {r['changes_per_month']:,} | {100 * r['change_rate_3m']:.2f}% | {100 * r['share_of_all_changes']:.0f}% | {100 * r['top5_catch']:.1f}% | {r['c_index']} |" for r in recs]
        lines.append('')
    G = out['genes_with_50plus_changes']
    lines += [f"## Genes with at least 50 changes ({G['count']} genes; median top-5% catch {100 * G['median_top5_catch']:.1f}%)", '',
              '| Best | Changes | Catch | | Worst | Changes | Catch |', '|---|---|---|---|---|---|---|']
    for a, z in zip(G['best'], G['worst'][::-1]):
        lines.append(f"| {a['symbol']} | {a['changes']} | {100 * a['top5_catch']:.0f}% | | {z['symbol']} | {z['changes']} | {100 * z['top5_catch']:.0f}% |")
    (OUT / 'breakdown.md').write_text('\n'.join(lines) + '\n'); print('\n'.join(lines))


if __name__ == '__main__':
    main()
