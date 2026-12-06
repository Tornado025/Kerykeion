"""What explains the misses? (secondary analysis, reads saved scores only)

For every 3-month label change of the final model's test months (Jan-Sep 2026),
record what happened and whether the change fell in the overall top 5%:
  transition       starting group -> new group (P, V, B, C)
  expert panel     the variant reached 3+ review stars in the change month
                   (expert panel / practice guideline) having had fewer before
  driver           who triggered it: a submitter new to the variant, an existing
                   submitter revising, or no submission changed (ClinVar)
  bulk             from bulk.change_kinds(1000)
  origin           germline / somatic / other (ClinVar OriginSimple)
  evidence before  number of submitters at prediction time (1 vs 2+)
Then the top-5% catch within each kind, and the mix of kinds among the worst
genes. Also: precision at the top of the list, calibration, and how early a
changed variant first entered the top 5% (lead time).
"""
import json
import numpy as np, pandas as pd
import build as b, train_all as T, bulk

B = T.BUILD; OUT = T.REPORTS; METHOD = 'boosted_21_+_variant_facts'
G = np.array(list('PVBC') + ['O'])
NAMES = dict(P='pathogenic', V='uncertain', B='benign', C='conflicting', O='other')


def top_share(score, frac=0.05):
    _, block = np.unique(-score, return_inverse=True); bw = np.bincount(block).astype(float)
    before = np.r_[0, np.cumsum(bw)[:-1]]; cap = frac * len(score)
    return np.clip((cap - before) / bw, 0, 1)[block]


def snap(mo, cols):
    return pd.read_parquet(B / f'snapshots/{mo}.parquet', columns=['vid'] + cols).set_index('vid')


def submitters_by_vid(mo):
    s = pd.read_parquet(B / f'parsed/{mo}_s.parquet', columns=['scv', 'vid', 'submitter_name', 'group'])
    return s


def drivers(change_month_index):
    """vid -> 'new submitter' | 'revision' | 'no submission changed' for changes in month m."""
    mo, pm = b.MONTHS[change_month_index - 1], b.MONTHS[change_month_index - 2]
    cur, prev = submitters_by_vid(mo), submitters_by_vid(pm)
    j = cur.join(prev.set_index('scv').group.rename('old'), on='scv')
    new_scv = j[j.old.isna()]; revised = j[j.old.notna() & (j.old != j.group)]
    old_pairs = set(zip(prev.vid.values, prev.submitter_name.astype(str).values))
    new_sub = {v for v, s in zip(new_scv.vid.values, new_scv.submitter_name.astype(str).values) if (v, s) not in old_pairs}
    return new_sub, set(revised.vid.tolist()) | set(new_scv.vid.tolist())


def main():
    if (OUT / 'explain_changes_raw.parquet').exists():
        sym = pd.read_csv(T.ROOT / 'monthly/variant_summary_2026-12.tsv.gz', sep='\t', usecols=['GeneID', 'GeneSymbol']).drop_duplicates('GeneID').set_index('GeneID').GeneSymbol
        return finish(pd.read_parquet(OUT / 'explain_changes_raw.parquet'), pd.read_parquet(OUT / 'explain_overall.parquet').to_dict('records'),
                      pd.read_parquet(OUT / 'explain_cal.parquet').to_dict('records'), pd.read_pickle(OUT / 'explain_tops.pkl'), sym)
    data = T.Data(); st = data.states; ids = data.ids
    sym = pd.read_csv(T.ROOT / 'monthly/variant_summary_2026-12.tsv.gz', sep='\t', usecols=['GeneID', 'GeneSymbol']) \
        .drop_duplicates('GeneID').set_index('GeneID').GeneSymbol
    kinds, _ = bulk.change_kinds(1000)
    months_needed = sorted({c + k for c in T.FINAL_TEST for k in (1, 2, 3)})
    stars = {m: snap(b.MONTHS[m - 1], ['stars']).stars for m in sorted(set(months_needed) | set(T.FINAL_TEST))}
    origin = snap(b.MONTHS[T.FINAL_TEST[0] - 1], ['origin']).origin
    drv = {m: drivers(m) for m in months_needed}
    ev, overall, lead_rows = [], [], []
    tops = {}
    for c in T.FINAL_TEST:
        a = np.load(OUT / f'scores/final_table1__{METHOD}__{c}.npy')
        rows = a[:, 0].astype(int); s3 = a[:, 1]; occ = a[:, 3].astype(bool); known = a[:, 4].astype(bool); d = a[:, 5].astype(int)
        top = top_share(s3); tops[c] = pd.Series(top, index=ids[rows])
        # precision and calibration over all variants with a known 3-month outcome
        for frac in (0.001, 0.01, 0.05):
            t = top_share(s3, frac); overall.append(dict(origin=c, frac=frac, reviewed=float(t.sum()), changes=float((t * occ).sum()),
                                                         all_changes=int(occ.sum()), n=len(s3)))
        k = known
        q = pd.qcut(pd.Series(s3[k]).rank(method='first'), 10, labels=False)
        cal = pd.DataFrame(dict(dec=q.values, p=s3[k], y=occ[k])).groupby('dec').mean()
        for dec, r in cal.iterrows(): lead_rows.append(dict(kind='calibration', origin=c, decile=int(dec), predicted=float(r.p), observed=float(r.y)))
        i = np.flatnonzero(occ); r = rows[i]; v = ids[r]; m = c + d[i]
        before, after = st[r, c], st[r, m]
        s_b = np.array([stars[c].get(x, 0) for x in v]); s_a = np.array([stars[mm].get(x, 0) for x, mm in zip(v, m)])
        all_rows, x = data.matrix(c); x = x[pd.Index(all_rows).get_indexer(r)]
        nsub = x[:, T.COLUMNS.index('submitters')]
        for j in range(len(i)):
            new_sub, any_sub = drv[m[j]]
            dr = 'new submitter' if v[j] in new_sub else ('revision' if v[j] in any_sub else 'no submission changed')
            ev.append(dict(origin=c, vid=int(v[j]), gene=int(data.gene[r[j]]), top=float(top[i[j]]), months=int(d[i[j]]),
                           frm=G[before[j]], to=G[after[j]], panel=bool(s_a[j] >= 3 and s_b[j] < 3), stars_before=int(s_b[j]),
                           driver=dr, bulk=kinds.get((int(v[j]), int(m[j])), 'no new submission'),
                           origin_type=str(origin.get(v[j], 'unknown')), single_submitter=bool(nsub[j] <= 1)))
    df = pd.DataFrame(ev); df.to_parquet(OUT / 'explain_changes_raw.parquet')
    pd.DataFrame(overall).to_parquet(OUT / 'explain_overall.parquet'); pd.DataFrame(lead_rows).to_parquet(OUT / 'explain_cal.parquet')
    pd.to_pickle(tops, OUT / 'explain_tops.pkl')
    return finish(df, overall, lead_rows, tops, sym)


def finish(df, overall, lead_rows, tops, sym):
    df['transition'] = df.frm + '->' + df.to
    df['origin_kind'] = np.where(df.origin_type.str.contains('somatic'), 'somatic or germline/somatic',
                                 np.where(df.origin_type == 'germline', 'germline', 'other / not stated'))
    clin = {'V->P': 'uncertain -> pathogenic', 'V->B': 'uncertain -> benign', 'P->V': 'pathogenic -> uncertain', 'B->V': 'benign -> uncertain',
            'P->B': 'pathogenic <-> benign', 'B->P': 'pathogenic <-> benign'}
    fallback = pd.Series(np.where(df.to == 'C', 'into conflicting', np.where(df.frm == 'C', 'conflict resolved', 'other')), index=df.index)
    df['change_kind'] = df.transition.map(clin).fillna(fallback)
    res = {}

    def tab(col):
        g = df.groupby(col).agg(changes=('top', 'size'), caught=('top', 'sum'))
        g['per_month'] = (g.changes / len(T.FINAL_TEST)).round(1); g['share'] = (g.changes / len(df)).round(3)
        g['top5_catch'] = (g.caught / g.changes).round(3)
        return g.drop(columns='caught').sort_values('changes', ascending=False)

    for col in ['change_kind', 'transition', 'driver', 'panel', 'bulk', 'origin_kind', 'single_submitter']:
        res[col] = tab(col).reset_index().to_dict('records')
    # driver x single submitter: the "unforecastable first opinion" cell
    res['driver_x_single_submitter'] = df.groupby(['single_submitter', 'driver']).agg(changes=('top', 'size'), catch=('top', 'mean')) \
        .round(3).reset_index().to_dict('records')
    # Worst and best genes (50+ changes): what their changes look like
    gg = df.groupby('gene').agg(changes=('top', 'size'), catch=('top', 'mean'), panel=('panel', 'mean'),
                                somatic=('origin_kind', lambda s: (s != 'germline').mean()),
                                new_sub=('driver', lambda s: (s == 'new submitter').mean()),
                                bulk=('bulk', lambda s: (s == 'bulk').mean()),
                                single=('single_submitter', 'mean'),
                                into_conflict=('change_kind', lambda s: (s == 'into conflicting').mean()))
    gg = gg[gg.changes >= 50].sort_values('catch'); gg['symbol'] = [sym.get(k, str(k)) for k in gg.index]
    top_kind = df[df.gene.isin(gg.index)].groupby('gene').transition.agg(lambda s: s.value_counts().index[0])
    gg['most_common_transition'] = top_kind
    res['worst_genes'] = gg.head(15).round(3).to_dict('records'); res['best_genes'] = gg.tail(10).round(3).to_dict('records')
    res['all_genes_mean'] = dict(panel=float(df.panel.mean()), somatic=float((df.origin_kind != 'germline').mean()),
                                 new_sub=float((df.driver == 'new submitter').mean()), bulk=float((df.bulk == 'bulk').mean()),
                                 single=float(df.single_submitter.mean()), into_conflict=float((df.change_kind == 'into conflicting').mean()))
    # Correlation across 402 genes: what predicts a gene's catch?
    res['gene_level_spearman_with_catch'] = {k: round(float(gg['catch'].corr(gg[k], method='spearman')), 3)
                                             for k in ['panel', 'somatic', 'new_sub', 'bulk', 'single', 'into_conflict']}
    # Precision at the top
    o = pd.DataFrame(overall).groupby('frac').mean()
    res['top_of_list'] = [dict(top=f'{100 * f:g}%', variants_reviewed_per_month=int(r.reviewed), changes_found_per_month=round(r.changes, 1),
                               precision=round(r.changes / r.reviewed, 4), share_of_changes=round(r.changes / r.all_changes, 3),
                               base_rate=round(r.all_changes / r.n, 5)) for f, r in o.iterrows()]
    lr = pd.DataFrame(lead_rows); cal = lr[lr.kind == 'calibration'].groupby('decile')[['predicted', 'observed']].mean()
    res['calibration_deciles'] = cal.round(5).reset_index().to_dict('records')
    # Lead time: for changes in the last test month's horizon, in how many of the earlier test months was the variant in the top 5%?
    lead = []
    for _, r in df[df.origin >= 40].iterrows():
        prior = [c for c in T.FINAL_TEST if r.origin - 3 <= c < r.origin]
        lead.append(dict(top_now=r.top, prior_months_in_top=float(np.mean([tops[c].get(r.vid, 0) for c in prior]))))
    L = pd.DataFrame(lead)
    res['lead_time'] = dict(changes=len(L), caught_now=float(L.top_now.mean()),
                            in_top_all_3_prior_months_given_caught_now=float((L[L.top_now > 0.5].prior_months_in_top > 0.99).mean()),
                            mean_prior_top_share_given_caught_now=float(L[L.top_now > 0.5].prior_months_in_top.mean()))
    # Ranking churn: overlap of consecutive top-5% lists
    ch = []
    for c0, c1 in zip(T.FINAL_TEST[:-1], T.FINAL_TEST[1:]):
        a0 = set(tops[c0][tops[c0] > 0.5].index); a1 = set(tops[c1][tops[c1] > 0.5].index)
        ch.append(len(a0 & a1) / max(1, len(a1)))
    res['top5_list_month_to_month_overlap'] = round(float(np.mean(ch)), 3)
    df.to_parquet(OUT / 'explain_changes.parquet')
    (OUT / 'explain.json').write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
