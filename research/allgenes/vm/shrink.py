"""Cut one month's raw ClinVar archives down to what the research needs.

Pure standard library (runs inside the existing app image). Keeps every
variant (GRCh38 rows) and every submission row; drops free text and replaces
bulky fields with small derived codes. The two files are processed in parallel.
No modelling choices are made here. Writes gzip TSV plus a JSON receipt.

Usage: python shrink.py RAW_DIR OUT_DIR YYYY-MM
"""
import gzip, hashlib, json, os, re, sys, time
from multiprocessing import Pool

PROTEIN = re.compile(r'\(p\.([^)]*)\)')
MISSENSE = re.compile(r'^[A-Z][a-z]{2}\d+[A-Z][a-z]{2}$')


def consequence(name):
    """Coarse molecular consequence from the HGVS name (NM_...:c.x (p.y))."""
    m = PROTEIN.search(name)
    if m:
        p = m.group(1)
        if 'fs' in p: return 'frameshift'
        if 'Ter' in p or '*' in p: return 'nonsense'
        if p.endswith('=') or p == '=': return 'synonymous'
        if MISSENSE.match(p): return 'missense'
        if 'del' in p or 'ins' in p or 'dup' in p: return 'inframe_indel'
        return 'protein_other'
    c = name.split(':c.', 1)[1] if ':c.' in name else ''
    if c:
        pos = re.split(r'[ACGTdinsup>_]', c, 1)[0]
        if '+' in pos or ('-' in pos and not pos.startswith('-')): return 'intronic_splice'
        if pos.startswith('-') or pos.startswith('*'): return 'utr'
        return 'coding_other'
    return 'other'


def count_items(value):
    if not value or value in ('-', 'na', 'not provided'): return 0
    return len([x for x in re.split(r'[|;]', value) if x])


VARIANT_OUT = ['VariationID', 'Type', 'GeneID', 'GeneSymbol', 'ClinicalSignificance', 'LastEvaluated', 'ReviewStatus',
               'NumberSubmitters', 'OriginSimple', 'n_conditions', 'consequence']
SUBMISSION_OUT = ['VariationID', 'ClinicalSignificance', 'DateLastEvaluated', 'ReviewStatus', 'CollectionMethod',
                  'Submitter', 'SCV', 'somatic', 'ContributesToAggregateClassification']


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 22), b''): h.update(block)
    return h.hexdigest()


def shrink(job):
    kind, src, dst = job
    started = time.time(); rows = kept = bad = 0; header = None
    with gzip.open(src, 'rt', encoding='utf-8', errors='replace', newline='') as f, \
         gzip.open(dst + '.tmp', 'wt', encoding='utf-8', compresslevel=5, newline='') as out:
        for line in f:
            if header is None:
                # submission_summary starts with '#' comment lines; the header is
                # the first line whose tab-split fields include VariationID.
                fields = line.rstrip('\r\n').lstrip('#').split('\t')
                if 'VariationID' in fields and len(fields) > 1:
                    header = fields; width = len(header); col = {c: i for i, c in enumerate(header)}
                    get = lambda parts, c: parts[col[c]] if c in col else ''
                    out.write('\t'.join(VARIANT_OUT if kind == 'variant_summary' else SUBMISSION_OUT) + '\n')
                continue
            if line.startswith('#'): continue
            parts = line.rstrip('\r\n').split('\t'); rows += 1
            if len(parts) != width: bad += 1; continue
            if kind == 'variant_summary':
                if parts[col['Assembly']] != 'GRCh38': continue
                rec = [get(parts, c) for c in VARIANT_OUT[:9]] + [str(count_items(get(parts, 'PhenotypeIDS'))), consequence(get(parts, 'Name'))]
            else:
                somatic = '1' if (get(parts, 'SomaticClinicalImpact') not in ('', '-') or get(parts, 'Oncogenicity') not in ('', '-')) else '0'
                rec = [get(parts, c) for c in SUBMISSION_OUT[:7]] + [somatic, get(parts, 'ContributesToAggregateClassification')]
            out.write('\t'.join(rec) + '\n'); kept += 1
    if header is None: raise ValueError(f'No VariationID header in {src}')
    os.replace(dst + '.tmp', dst)
    return kind, dict(rows=rows, kept=kept, malformed=bad, seconds=round(time.time() - started, 1), out_bytes=os.path.getsize(dst),
                      source_columns=header, raw_bytes=os.path.getsize(src), raw_sha256=sha256(src),
                      **(json.load(open(src + '.meta.json')) if os.path.exists(src + '.meta.json') else {}))


def main():
    raw, out, month = sys.argv[1:4]
    receipt = dict(month=month, started=time.strftime('%Y-%m-%dT%H:%M:%S'))
    jobs = [(k, os.path.join(raw, f'{k}_{month}.txt.gz'), os.path.join(out, f'{k}_{month}.tsv.gz')) for k in ('variant_summary', 'submission_summary')]
    with Pool(2) as pool:
        for kind, stats in pool.imap_unordered(shrink, jobs): receipt[kind] = stats
    receipt['finished'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    with open(os.path.join(out, f'receipt_{month}.json'), 'w') as f: json.dump(receipt, f, indent=1)
    print(json.dumps({k: (v if not isinstance(v, dict) else {x: v[x] for x in ('rows', 'kept', 'malformed', 'seconds', 'out_bytes')}) for k, v in receipt.items()}), flush=True)


if __name__ == '__main__':
    main()
