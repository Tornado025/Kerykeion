# Demo runbook

About 10 minutes. Show the databases first, then the app, then the research.
The example throughout is **variant 188342** (TP53), because one expert panel changed its mind and you can see that in all three databases.

## Before you start

- Plug in the Samsung SSD. Docker keeps its disk on it, so without it there are no local databases.
- Close Chrome tabs, Adobe apps and anything else heavy. The Mac has 8 GB of memory.
- Start everything 15 minutes early: `scripts/start_demo.sh`, then open http://127.0.0.1:8001.
- Open each query window in advance and run each query once.

| Database | How to show it (local setup) |
|---|---|
| PostgreSQL | DBeaver or pgAdmin: host `localhost`, port `55433`, database and user `kerykeion` |
| MongoDB | `mongosh "mongodb://localhost:27018/kerykeion"` |
| Neo4j | Browser at http://localhost:17475, connect to `bolt://localhost:17688`, user `neo4j` |

The local password for PostgreSQL and Neo4j is the default in `.env.example`.

## 1. The problem (1 minute)

> "Labs classify DNA variants as harmful, harmless or uncertain, and they change their minds. ClinVar's website shows today's answer only. We keep every month's answer, and we predict which answers will change next."

## 2. PostgreSQL: the source of truth (4 minutes)

**History of one variant.** It goes from B (benign) in January 2025 to V (uncertain) in February.

```sql
SELECT r.label, s.aggregate_class, s.review_stars, s.n_p, s.n_vus, s.n_b
FROM variant_state s JOIN release r USING (release_id)
WHERE s.variant_id = 188342
ORDER BY r.release_date;
```

**Time travel: what did each lab say in January 2025?** Change the label to `2025-02` and run it again.

```sql
SELECT a.scv_accession, av.version_no, av.class_code, sb.submitter_name
FROM assertion_version av
JOIN clinical_assertion a USING (scv_accession)
JOIN submitter sb USING (submitter_id)
JOIN release r ON r.label = '2025-01'
WHERE a.variant_id = 188342
  AND av.first_release_id <= r.release_id
  AND (av.last_release_id IS NULL OR av.last_release_id > r.release_id);
```

> "In January three labs said uncertain and one said benign, but the result was benign. The one was an expert panel, which outranks single labs. In February the panel changed to uncertain, so the result changed."

**Storage saved by keeping versions.** 173,721 rows instead of 2,980,127.

```sql
SELECT (SELECT count(*) FROM assertion_version) AS versions_stored,
       (SELECT sum(assertion_count) FROM variant_state) AS rows_if_copied_monthly;
```

**Normalization in use.** The from and to classes are not stored in `change_event`. The view `event_details` joins `variant_state` twice to get them.

```sql
SELECT from_class, to_class, count(*)
FROM event_details WHERE change_type = 'semantic'
GROUP BY 1, 2 ORDER BY 3 DESC;
```

**The database refuses bad history.** This tries to add a second version that overlaps an existing one. It should fail with an exclusion constraint error, and that is the point.

```sql
BEGIN;
INSERT INTO assertion_version
SELECT scv_accession, 99, class_code, status_code, date_evaluated,
       5, NULL, content_hash, raw
FROM assertion_version
WHERE scv_accession = 'SCV000276938' AND version_no = 1;
ROLLBACK;
```

**The index in use.** Look for "Bitmap Index Scan" and a time of about a millisecond, out of 896,935 rows.

```sql
EXPLAIN ANALYZE SELECT * FROM variant_state WHERE variant_id = 188342;
```

## 3. MongoDB: the evidence (1 minute)

> "Each lab's submission has long free text and fields that vary, so it suits documents."

```js
db.scv_evidence.findOne({ variant_id: 188342 })
```

```js
db.scv_evidence.aggregate([
  { $match: { gene_symbol: "TP53", last_release_id: null } },
  { $group: { _id: "$class_code", n: { $sum: 1 } } },
  { $sort: { n: -1 } }
])
```

## 4. Neo4j: who disagrees with whom (1 minute)

> "Questions about connections are short in a graph and long in SQL."

The labs around our variant, as a picture:

```cypher
MATCH p = (:Submitter)-[:ASSERTED]->(:Variant {id: 188342})-[:IN_GENE]->(:Gene)
RETURN p
```

Pairs of labs where one says harmful and the other says harmless:

```cypher
MATCH (a:Submitter)-[x:ASSERTED]->(v:Variant)<-[y:ASSERTED]-(b:Submitter)
WHERE x.to_release IS NULL AND y.to_release IS NULL
  AND x.class_code = 'P' AND y.class_code = 'B'
RETURN a.name, b.name, count(DISTINCT v) AS disagreements
ORDER BY disagreements DESC LIMIT 5
```

## 5. The app and the prediction (3 minutes)

1. Open variant 188342 and switch between January and February 2025.
2. Open the Review queue: "the same data, ordered by chance of changing".
3. Show that predictions are ordinary rows too:

```sql
SELECT f.priority_rank, g.gene_symbol, f.variant_id,
       round((f.cumulative_probabilities->>2)::numeric * 100, 1) AS pct_within_3_months
FROM timing_forecast f
JOIN timing_run t USING (run_id)
JOIN variant v USING (variant_id)
JOIN gene g USING (gene_id)
WHERE t.run_id = (SELECT run_id FROM timing_run ORDER BY origin_release_id DESC, run_id DESC LIMIT 1)
ORDER BY f.priority_rank LIMIT 10;
```

4. Finish with the research result:

> "The app covers three genes. For the paper we ran the same idea on all genes: 48 months, 4.6 million variants. Reviewing the top 5% finds 28.5% of the coming changes, against 5% at random."

## Questions you are likely to get

**Why three databases?** PostgreSQL holds the facts and enforces the rules. MongoDB holds long, uneven evidence documents. Neo4j answers connection questions. The last two are copies and can be rebuilt from PostgreSQL.

**How do they stay in step?** When a release is loaded, a row goes into `outbox_event`. A separate step delivers it to each database and marks it as delivered. If one is down, that delivery is retried later. So they agree eventually, not instantly.

**Why is AssertionVersion a weak entity?** Version number 2 means nothing alone. It needs the assertion it belongs to, so the key is (scv_accession, version_no).

**Why did you store variant_state if it can be calculated?** Speed, and because we check it against ClinVar's own answer every month. It matches 99.94% of the time.

**Is the model good?** At ordering variants, yes: C-index 0.786 against 0.589 for the simple baseline. It does not give exact dates, and even in the top 5% most variants do not change (1.6% do, against 0.28% overall).

**Can doctors use it to diagnose?** No. It says which classifications to re-check first, not which variants cause disease.
