# Kerykeion: full project context

This file collects everything known about the project in one place, for anyone writing a paper, a report or a presentation about it. It covers the question, the background, the data, the database, the model, the results, the app, how it is deployed, and an honest list of what is weak, unfinished or was wrong at some point.

All numbers were measured on the deployed database (snapshot of 29 November 2026) or taken from files in `reports/`. Where a number is an estimate, it says so.

**Update, 5 December 2026:** the paper now covers every gene, with a frozen methodology (official label, start group O excluded, 21 features, no gene flags). The three genes described here became part of the development set. See `docs/ALL_GENES.md`; this file still describes the three-gene app accurately.

Related files:

- `docs/ALL_GENES.md`: all-gene study methodology, development results and status

- `reports/timing/RESULTS.md`, `reports/timing/results.json`, `reports/timing/selection.json`: current model results
- `reports/RESULTS.md`: the earlier fixed-window experiment, which produced a null result
- `docs/TIMING_MODEL.md`: model notes
- `docs/HISTORICAL_EXPANSION.md`: the plan for importing 2023–2024
- `docs/PHYSICAL_SCHEMA.md`, `migrations/`: the database
- `docs/AUTHENTICATION.md`: accounts and password-reset email
- `docs/DEMO_GUIDE.md`: the older demo walkthrough

---

## 1. The question

**The data question:** ClinVar publishes a new monthly release, and each one overwrites the last; the website shows only today's labels. Can we:

1. rebuild exactly what ClinVar said about every variant in every past month;
2. record each change of label as an event, with what changed and when;
3. rank variants by how soon their label is likely to change next, so labs know what to re-check first?

The forecasting part asks a question that existing tools do not: not "is this variant pathogenic?" but "how soon will ClinVar's label for it change?". It is a survival (time-to-event) problem, not a classification problem.

The problem statement in one spoken line: *"Classifications change. The website only shows the latest one. And labs need to know which of thousands of variants to re-check first. Kerykeion keeps every monthly version, shows exactly what changed and when, and ranks variants by how soon they are likely to change."*

---

## 2. Background, for readers who are not geneticists

### Samples: no biopsy needed

- **Germline (inherited) testing** looks for a variant present from birth in every cell, so a blood draw or saliva sample is enough. BRCA1/BRCA2 hereditary breast and ovarian cancer testing is germline. Almost all of the records we use are germline.
- **Somatic (tumour) testing** needs tumour tissue from a biopsy or surgery. TP53 is often tested that way too, and somatic variants use a different, four-tier scale (Li et al. 2017). Our importer keeps germline classifications only.
- Not every patient is tested. Germline testing is offered on criteria such as personal or family history of breast, ovarian, pancreatic or prostate cancer, or a known family variant.

### From sample to label: variant calling versus classification

| Step | What happens | Who |
|---|---|---|
| DNA extraction | DNA taken from blood or saliva | Lab technologists |
| Sequencing | A gene panel is captured and read as millions of short reads | Instruments |
| Alignment | Reads placed on the reference genome (GRCh38) | Bioinformatics pipeline |
| Variant calling | Software such as GATK lists every position where the person differs; output is a VCF file | Pipeline |
| Annotation | Standard name (e.g. `NM_000059.4(BRCA2):c.9118-1G>A`), population frequency, predictions | Pipeline and variant scientists |
| Classification | ACMG/AMP rules applied; one of five labels chosen | Variant scientists |
| Sign-out | Report reviewed and signed | Board-certified lab director |
| Sharing | Classification submitted to ClinVar, usually in batches | The lab |

Variant calling is the automated step. This project is about classification, the human judgement after it, and how that judgement changes over time.

### Why there are so many variants per gene

- The coding part of BRCA2 is about 10,000 letters long (3,418 amino acids); BRCA1 encodes 1,863 amino acids, TP53 393. Any letter can change to three others, letters can be deleted or inserted, and introns can carry changes too.
- Most changes are very rare, often found in one family. Millions of people have been tested, so tens of thousands of distinct changes have been seen.
- In our data (Nov 2026): BRCA2 21,766 variants, BRCA1 15,413, TP53 3,959. 76% are single-letter changes (31,105); the next most common types are deletions (5,836), duplications (2,052), indels (806), insertions (778) and microsatellites (536).
- Groups in Nov 2026: pathogenic or likely pathogenic 26.7%, benign or likely benign 26.3%, uncertain 19.1%, conflicting 22.4%, other 5.4%.

### A variant is not a patient

| ClinVar term | Meaning | Our table | Rows |
|---|---|---|---|
| Variation (VCV) | One distinct DNA change | `variant` | 41,138 |
| Submission (SCV) | One lab's classification of that variant; it may rest on one patient or many; no patient data is stored | `clinical_assertion` | 141,705 |
| Submission version | Each update a lab makes to its SCV | `assertion_version` | 173,721 |
| Monthly state | What ClinVar's summary said for the variant in one release | `variant_state` | 896,935 |

Labs per variant (Nov 2026): one lab 36.6%, 2–3 labs 36.7%, 4–9 labs 20.1%, 10 or more 6.6%.

Largest submitters for these genes: Labcorp (formerly Invitae) 23,717 submissions, Ambry Genetics 21,334, Color Health 9,349, ENIGMA 7,424, University of Washington 6,726, GeneDx 6,322.

### How a lab decides a label

ACMG/AMP evidence codes with fixed strengths, combined by fixed rules (Richards et al. 2015). Examples:

| Evidence | Code | Direction |
|---|---|---|
| Change breaks the protein (e.g. splice site) in a loss-of-function gene | PVS1, very strong | Pathogenic |
| Experiment shows loss of function | PS3, strong | Pathogenic |
| Absent or extremely rare in healthy populations | PM2, moderate | Pathogenic |
| Computer predictions say damaging | PP3, supporting | Pathogenic |
| Allele frequency above 5% in healthy populations | BA1, stand-alone | Benign |
| Experiment shows normal function | BS3, strong | Benign |

- Tavtigian et al. (2018) showed the rules act like a Bayesian calculation: a 10% prior, with odds ratios of about 2 (supporting), 4 (moderate), 18.7 (strong) and 350 (very strong).
- Without enough evidence either way, the answer is "uncertain significance" (VUS).
- Within a lab: drafted by a variant scientist, checked by a second reviewer, signed by the director.
- Across labs: ClinVar combines submissions into one summary. Meaningful disagreement gives "conflicting classifications", our group C.
- Expert panels: ENIGMA for BRCA1/2 (Spurdle et al. 2012), and ClinGen for TP53. An expert-panel classification gets 3 stars and replaces the lab-by-lab summary. In Nov 2026, 7,811 of our variants (19%) had a 3-star classification.

### Why labs re-check old variants

Triggers: a new patient with the same variant; new population data; new functional experiments (Findlay et al. 2018 measured nearly 4,000 BRCA1 single-letter changes in one experiment); refined gene-specific rules; ClinVar conflict flags; doctor requests and periodic-review policies. ACMG says labs should re-evaluate, but routine re-evaluation of everything is likely to be impractical (Deignan et al. 2019).

What our data shows (Jan 2025 – Nov 2026):

| Measure | Value |
|---|---|
| Lab submissions updated at least once | 25,017 |
| Updates in total | 32,016 |
| Updates with a new evaluation date | 27,770 |
| Updates where the lab changed its classification | 1,615 (5%) |
| ... uncertain → benign | 1,364 |
| ... uncertain → pathogenic | 188 |
| ... benign → uncertain | 37 |
| ... pathogenic → uncertain | 24 |

**The key motivating number:** about 95% of lab updates keep the same answer, so most re-checking confirms what the lab already said. Pointing labs at the variants most likely to change is a better use of that effort.

Note: `version_no` in `assertion_version` is our own local version counter within the archive window, not ClinVar's SCV version suffix. Version 1 is the state first seen in January 2025.

### Group changes in ClinVar's summary

2,412 change events in total: 2,234 are real changes of group, and 178 change only the review status. The most common transitions:

| Transition | Count |
|---|---|
| V → C (uncertain becomes conflicting) | 912 |
| O → V | 210 |
| B → C | 198 |
| V → B | 187 |
| C → B | 159 |
| O → B | 143 |
| C → P | 137 |
| O → P | 120 |

Variant-months that could change: 860,712, of which 2,234 changed, a rate of 0.26% per month (rounded to "about 0.3%" in places).

---

## 3. Published evidence for each part of the problem

| Part of the problem | Paper | Number used |
|---|---|---|
| Five-step scale; "uncertain" cannot be acted on | Richards et al. 2015, Genet Med 17(5):405–424 | 5 terms |
| Labels change after reports go out | Mersch et al. 2018, JAMA 320(12):1266–1274 | 7.7% of unique uncertain variants reclassified; 59,955 amended reports from one lab |
| ClinVar shifts every release | Davidson, Kondrashova, Leonard et al. 2022, Hum Mutat 43(12):2054–2062 | 0.6–6.4% of variants change group per twice-yearly release (121 cancer genes, 2015–2021) |
| Interpretation falls behind discovery | Bonetti, Tini, Mazzarella 2024, J Transl Med 22:713 | VUS reported about 30× faster than resolved |
| Labs disagree | Zukin, Culver et al. 2023, Genet Med 25(7):100837 | 5.1% of patients with a non-negative result had a clinically significant conflict |
| Cannot re-check everything | Deignan et al. 2019, Genet Med 21(6):1267–1270 | Routine re-evaluation "likely to be impractical" |
| ClinVar's interface does not track history or conflicts well | Henrie et al. 2018 (ClinVar Miner), Hum Mutat 39(8):1051–1060 | Built so submitters could find and prioritise conflicts |
| Existing ML predicts the true class | Favalli et al. 2021 (RENOVO), Am J Hum Genet 108(4):682–695 | Bonetti 2024: RENOVO correctly classified 82.6% of 10,196 later-reclassified VUS; weaker on consortium-curated genes such as BRCA1/2 |
| Language models on submission text | Li et al., ClinVar-BERT, medRxiv 2024 (later Genome Medicine) | AUROC 0.927 |

These were opened and checked for the quoted numbers. Background references (Landrum 2018, McKenna 2010, Li 2017, Tavtigian 2018, Findlay 2018, Spurdle 2012, Singer & Willett 1993, Harrell 1982) were checked against Crossref records. The PostgreSQL and scikit-learn documentation references used in the report were not re-checked.

---

## 4. Data

| Item | Value |
|---|---|
| Source | NCBI ClinVar monthly archives: `variant_summary` and `submission_summary` (tab-delimited) |
| Months | 23 releases, January 2025 – November 2026, release ids 1–23 |
| Genes | BRCA1 (GeneID 672), BRCA2 (675), TP53 (7157) |
| Build | GRCh38 rows only |
| Classification channel | Germline only |
| Scope | Variants assigned to one of the three GeneIDs; adapter version `germline-grch38-single-gene-v1` |
| Release date | From the archive file's Last-Modified date, checked to fall in the labelled month |
| Groups | P (pathogenic / likely), V (uncertain), B (benign / likely), C (conflicting), O (other) |
| Review stars | 4 practice guideline, 3 expert panel, 2 multiple submitters with no conflicts, 1 criteria provided, 0 otherwise |

Observed variants per month grew from about 37,200 (Aug 2025) to about 40,900 (Oct 2026).

The earlier experiment found 547 variant-release reconstruction mismatches against ClinVar's own summary group (`reports/source_mismatches.csv`).

---

## 5. Database and system

### Stores

- **PostgreSQL 16:** the system of record, normalised to BCNF, with time-versioned rows.
- **MongoDB 7:** a derived store for raw evidence and feature documents.
- **Neo4j 5:** a derived graph of submitters, variants, releases and changes.

The two NoSQL stores are fed from PostgreSQL through a transactional **outbox** (`outbox_event`, 379 events, 0 pending at snapshot), so PostgreSQL never waits on them and they can be rebuilt by replay (`scripts.reconcile`).

### Time in the relational model

- Each submission version has a half-open validity interval `[first_release_id, last_release_id)`, with a NULL end meaning "still current".
- A GiST exclusion constraint (`btree_gist`) stops two versions of the same SCV from overlapping in time.
- Rebuilding any past month is one predicate: `int4range(first_release_id, last_release_id, '[)') @> :release`.
- `feature_materialization` has `CHECK (lineage_max_release <= origin_release_id)`, so no stored model input can depend on a later month. Each row is sealed with a hash, and the code refuses to rewrite a sealed input.

### Normalisation decisions

- **VARIANT_STATE:** `is_conflicting` was removed because it depends only on the class code; it is recovered through the view `class_conflict_rule`.
- **CHANGE_EVENT:** `from_class` and `to_class` were removed because they are determined by the two states; they are recovered through the view `event_details` (composite foreign keys to `variant_state`). Querying `change_event.from_class` directly fails by design; use `event_details`.

### Tables

PostgreSQL has 26 base tables. The largest:

| Table | Size |
|---|---|
| `drift_prediction` (earlier experiment, 13.9M rows) | 2.3 GB |
| `feature_materialization` (1.79M rows) | 1.3 GB |
| `assertion_version` | 235 MB |
| `prediction_outcome` | 130 MB |
| `timing_forecast` (284,657 rows) | 106 MB |
| `variant_state` | 92 MB |

Total database size: about 4.3 GB. Other counts: 367 submitters, 356 `model_version` rows (earlier experiment), 7 timing runs.

Groups of tables by migration:

- `001`: core domain, history, events, earlier-experiment models and predictions
- `002`: submitter aliases
- `003`: `timing_run`, `timing_forecast`
- `004`: accounts (`app_user`, `auth_session`, `password_reset`, `auth_rate_limit`)

### MongoDB collections

| Collection | Documents | Contents |
|---|---|---|
| `scv_evidence` | 173,721 | One per submission version, including the raw ClinVar row |
| `feature_vectors` | 1,793,870 | Model inputs per variant per month, with hash and lineage |
| `etl_runs` | 23 | One import log per release |
| `prediction_explanations` | 356 | Notes stored with earlier-experiment models |

Use `countDocuments`, not `estimatedDocumentCount`; the estimate was stale at one point.

### Neo4j graph

| Element | Count | Key properties |
|---|---|---|
| `(:Gene)` | 3 | symbol |
| `(:Variant)` | 41,061 | id, name, dataset |
| `(:Submitter)` | 367 | id, name |
| `(:Release)` | 22 | id, label |
| `[:IN_GENE]` | 41,061 | |
| `[:ASSERTED]` | 173,721 | scv, version, class_code, from_release, episode, date_evaluated |
| `[:CHANGED]` | 2,412 | type, event_id, from_class, to_class, at_release |

Example result: labs with submissions on variants that changed in August 2025 were Ambry Genetics 572, Labcorp 425, Color 195, GeneDx 112 and Quest 97.

### Draw.io diagrams versus the implementation

The ER, relational, DFD and normalisation diagrams (`ClinVar_All_Diagrams_Revised_v5.drawio`, 11 pages) differ from the running schema in places. Fix the diagrams or note the differences in the report:

- `drift_prediction.drift_score` in the diagram is `score` in the database.
- `realized_label` sits in `prediction_outcome`, not in `drift_prediction`.
- The `timing_run` and `timing_forecast` tables (the current model) are not drawn.
- `gene` has `description`, not `hgnc_id`.
- `classification_term` has only `(class_code, label)`.
- `release` also has `manifest_sha256`, `label`, `provenance`, `imported_at` and `stats`.
- The account tables (migration 004) and `submitter_alias` are not drawn.
- The architecture figure (three stores plus outbox) is not in the draw.io file.

---

## 6. The model

### Target and censoring

- **Target:** the first change of classification group after the starting month, within 6 months. A change that later reverses still counts.
- **Starting month (landmark, "origin"):** every month each variant is observed starts a new forecast.
- **Censoring:** follow-up stops at the first change, the first month the variant is missing from the archive, the end of the archive (Nov 2026), or 6 months. A variant we stop seeing is not counted as "did not change".

### Survival analysis in plain terms

- Hazard h(t): the chance of changing in month t, given no change before t.
- Survival S(k) = (1 − h(1)) × ... × (1 − h(k)); the chance of a change within k months is 1 − S(k).
- **Person-period table** (Singer & Willett 1993): one row per variant, per starting month, per month watched; only the change month is labelled 1. Maximising the discrete survival likelihood on this table equals fitting an ordinary binary classifier on its rows, so a standard classifier can be the hazard model. A `months_ahead` input lets the hazard vary by month.

### Worked example: variant 267716

`NM_000059.4(BRCA2):c.9118-1G>A` is a splice-acceptor change, one letter before an exon starts.

- History: P from Jan to Jul 2025, C from Aug 2025 to May 2026, P from Jun 2026.
- Inputs at May 2026: group C, 1 star, 7 labs (6 pathogenic, 1 uncertain), 1 past change, 9 months since that change, newest evaluation 228 days old, 1 of 7 submissions revised in the last 3 months.
- Forecast from May 2026: monthly hazards 1.13%, 1.12%, 1.11%, 1.07%, 1.06%, 1.05%. Cumulative: 1.13%, 2.25%, 3.35% (3 months), 4.43%, 5.49%, 6.54% (6 months).
- Rank 301 of 40,305 by 3-month chance (top 1%); its monthly hazard was over four times the 0.26% average.
- It changed in month 1 (C → P, June 2026).
- Later forecasts, once it settled as P: rank 5,106 (Jun), 5,306 (Jul), 7,594 (Aug), 5,297 (Sep), 10,386 (Oct), 14,061 (Nov 2026).

### The 39 inputs

| Group | Inputs | Meaning |
|---|---|---|
| Current label (5) | class_P, class_V, class_B, class_C, class_O | One-hot current group |
| Review and size (3) | stars, submitters, assertions | Review stars; number of labs; number of submissions |
| Vote split (3) | n_p, n_vus, n_b | Submissions saying pathogenic, uncertain, benign |
| Gene (3) | gene_BRCA1, gene_BRCA2, gene_TP53 | One-hot gene |
| History (4) | history_length, past_changes, releases_since_change, releases_since_submission | Months seen; group changes so far; months since the last change; months since the newest submission version appeared |
| Last month's movement (5) | assertion_delta, submitter_delta, p_delta, v_delta, b_delta | Change in each count since the previous month |
| New activity (4) | arrivals_1, arrivals_3, arrivals_6, new_submitters_3 | Submissions first seen in the last 1, 3 or 6 months; new labs in the last 3 months |
| Evaluation dates (4) | newest_evaluation_age, oldest_evaluation_age, evaluation_missing_fraction, recent_revision_share | Days since the newest and oldest evaluation (-1 if none); share with no date; share revised in the last 3 months |
| Derived (7) | pathogenic_share, uncertain_share, benign_share, change_density, assertions_per_submitter, log_assertions, log_submitters | Vote fractions; changes per month seen; submissions per lab; log counts |
| Time (1) | months_ahead | Which month ahead (1–6) the row is about |

The first 14 (current label to gene) are the "static" snapshot set; the other 25 are history. Definitions are in `backend/ml.py` (`STATIC`, `TEMPORAL`) and `backend/timing.py` (`EXTRA`).

### Learner and training details

- **Learner:** scikit-learn `HistGradientBoostingClassifier` with `max_iter=100`, `max_leaf_nodes=7`, `min_samples_leaf=150`, `l2_regularization=30`, `learning_rate=0.05`, no early stopping, `random_state=42`. It bins each input into at most 255 buckets and fits 100 small trees in sequence, each to the remaining errors, shrinking each one.
- **Alternatives tried:** a regularised `LogisticRegression` (`C=0.05`, scaled inputs), a constant-hazard baseline, and a class-hazard baseline (rate by current group, smoothed towards the overall rate with weight 500).
- **Rare events:** every change row is kept, plus a random 2.5% of no-change rows weighted ×40, so the true event rate is preserved. No class balancing.
- **Calibration:** a one-input logistic regression on the logit of the boosted score (Platt scaling), fitted on the 3 starting months just before the test month. Baselines are not calibrated.
- **Model choice:** made on development months only, by a rule fixed in advance: the lowest 3-month IPCW Brier score among the learned models. Boosted 0.0051 beat logistic 0.0221.

### Splits

| Stage | Starting months | Outcomes it may see |
|---|---|---|
| Development | Aug 2025, Oct 2025, Nov 2025 (releases 8, 10, 11) | Up to May 2026 (release 17) |
| Test | May – Oct 2026 (releases 17–22) | Up to Nov 2026 (release 23) |
| Live forecast | Nov 2026 (release 23) | None yet |

For test month c: training uses starting months 1 to c−4 with outcomes cut off at c−3; calibration uses starting months c−3 to c−1 with outcomes up to c; the test scores variants at c against months c+1 onwards. Baselines are fitted on all starting months before c.

| Test month | Training starting months | Training outcomes to | Calibration months | Outcomes scored | Sampled rows | Change rows | Unsampled exposures |
|---|---|---|---|---|---|---|---|
| May 2026 | Jan 2025 – Jan 2026 | Feb 2026 | Feb – Apr 2026 | Jun – Nov 2026 (6) | 65,034 | 7,177 | 2,330,908 |
| Jun 2026 | Jan 2025 – Feb 2026 | Mar 2026 | Mar – May 2026 | Jul – Nov (5) | 71,434 | 7,819 | 2,563,652 |
| Jul 2026 | Jan 2025 – Mar 2026 | Apr 2026 | Apr – Jun 2026 | Aug – Nov (4) | 77,628 | 8,090 | 2,797,643 |
| Aug 2026 | Jan 2025 – Apr 2026 | May 2026 | May – Jul 2026 | Sep – Nov (3) | 83,938 | 8,489 | 3,033,597 |
| Sep 2026 | Jan 2025 – May 2026 | Jun 2026 | Jun – Aug 2026 | Oct – Nov (2) | 90,017 | 8,519 | 3,270,682 |
| Oct 2026 | Jan 2025 – Jun 2026 | Jul 2026 | Jul – Sep 2026 | Nov (1) | 95,994 | 8,623 | 3,509,263 |
| Nov 2026 (live) | Jan 2025 – Jul 2026 | Aug 2026 | Aug – Oct 2026 | not yet known | 102,688 | 9,161 | 3,749,377 |

There are more change rows than real changes (2,234) because one real change is the "first change" for each of the up-to-6 earlier starting months that were watching it.

### Is it gene-specific?

No. It is one global model across the three genes, with gene as three of the 39 inputs.

Adding genes is a rebuild, not a top-up:

- The gene list is hard-coded in `etl/archive.py` (`GENES`) and in `backend/ml.py`'s gene one-hots.
- New one-hot keys change every sealed input hash, so it has to be a new dataset version.
- The saved extracts are filtered to the three genes and the raw files are not kept, so all monthly archives must be re-downloaded.
- The first import ran at about 20 minutes per month on the original machine.
- Disk on the deployment VM is the binding limit (about 7.8 GB free at snapshot).
- `docs/HISTORICAL_EXPANSION.md` records a long-term target of 40 genes, deferred.

---

## 7. Results (held-out test months)

### Averages

| Method | Changes caught in top 5% within 3 months | C-index | Average precision, 3 months |
|---|---|---|---|
| Constant hazard | 5.1% | 0.500 | 0.0031 |
| Class hazard (rate by current group) | 20.1% | 0.701 | 0.0069 |
| **Boosted hazard (selected)** | **41.5%** | **0.856** | **0.0202** |

- The 3-month columns average May–Aug 2026: the four test months with 3 months of follow-up.
- The C-index averages May–Sep 2026; October 2026 has only one month of follow-up and so no comparable pairs.
- IPCW Brier at 3 months is about 0.003 for every method.

### Per test month

| Starting month | Variants | First changes seen | Follow-up | C-index: model / by group / constant | Top 5% catch at 3 months: model / by group / constant | 3-month AP: model |
|---|---|---|---|---|---|---|
| May 2026 | 40,305 | 226 | 6 | 0.862 / 0.744 / 0.5 | 41.9% / 22.2% / 6.0% (117 changes) | 0.0188 |
| Jun 2026 | 40,320 | 221 | 5 | 0.866 / 0.741 / 0.5 | 45.6% / 20.0% / 5.6% (125) | 0.0217 |
| Jul 2026 | 40,528 | 204 | 4 | 0.868 / 0.725 / 0.5 | 47.6% / 20.4% / 6.1% (147) | 0.0274 |
| Aug 2026 | 40,759 | 113 | 3 | 0.853 / 0.649 / 0.5 | 31.0% / 17.7% / 2.7% (113) | 0.0129 |
| Sep 2026 | 40,777 | 100 | 2 | 0.829 / 0.647 / 0.5 | n/a | n/a |
| Oct 2026 | 40,859 | 59 | 1 | n/a | n/a | n/a |

Changes per month are lumpy. Month-1 changes per test month: 5, 20, 93, 13, 41, 59. Top-5% catch within 1 month for the model: 60%, 25%, 50.5%, 61.5%, 39%, 20.3%; for the by-group baseline: 20%, 20%, 22.6%, 0%, 22%, 18.6%.

### Calibration

Pooled over May–Aug 2026, the top decile had a predicted 3-month change rate of 1.40% against 1.49% observed, and held 242 of the 502 changes (48%).

### Exact timing: not improved

Among changes actually observed, the mean error in the predicted month is the same for all methods, about 1.1–2.5 months depending on the test month (May 1.30, Jun 1.34, Jul 1.47, Aug 1.07, Sep 1.88, Oct 2.46 for the model). **The model improves the order of variants, not the exact month.**

### Development months

| Starting month | C-index: boosted / by group / logistic |
|---|---|
| Aug 2025 | 0.745 / 0.730 / 0.711 |
| Oct 2025 | 0.752 / 0.729 / 0.705 |
| Nov 2025 | 0.696 / 0.668 / 0.669 |

On development months the gain over the by-group baseline was small. On test months it was much larger, possibly because the later models had more history to train on; this was not tested. The development 3-month Brier scores of the two baselines (0.0039 constant, 0.0041 by group) were slightly better than boosted (0.0051); the fixed rule compared only the two learned models.

### Why the C-index is the headline

- It measures order, which is the lab's job: re-check the top of the list.
- It handles censoring: pairs are compared only when the order is known.
- It is not fooled by the rare event. Predicting "nothing changes" is 99.7% accurate but scores 0.5.
- It needs no threshold or window.
- Implementation (`backend/timing.py:concordance`): risk is the 6-month cumulative probability; ties in risk count as half; pairs with the same event month are left out (Harrell-style, not Uno's).
- Average precision looks tiny only because the base rate is about 0.3%. At 0.0202 against 0.0031 for the constant baseline, it is about 6.5× better.
- Brier scores are nearly identical across methods because the many easy no-change rows dominate them.

---

## 8. Earlier experiment: a fixed-window null result

Before the survival model, the project trained fixed-window yes/no models ("will the group differ after 1 or 3 months?") with logistic regression and boosted trees, comparing snapshot inputs with history inputs (`reports/RESULTS.md`, 348 runs, `drift_prediction` with 13.9M rows).

**Result:** history inputs did not reliably beat the snapshot.

| Method | Horizon | Evaluated origins | Mean AP difference (history minus snapshot) | 95% block-bootstrap interval |
|---|---|---|---|---|
| Logistic | 1 | 17 | −0.00440 | [−0.00948, −0.00045] |
| Logistic | 3 | 15 | −0.00209 | [−0.00500, 0.00055] |
| Boosted | 1 | 17 | +0.00163 | [−0.00067, 0.00395] |
| Boosted | 3 | 15 | −0.00330 | [−0.00896, 0.00270] |

Three intervals include zero; the logistic 1-month interval is entirely below zero, so history slightly hurt there. The fixed-window framing was also flawed: a reversal (P → C → P) looks like "no change", rows with unknown futures are wasted, and every window needs its own model. This motivated the survival model. The null result is kept and reported.

**Not done:** we did not run an ablation of the timing model with snapshot-only inputs, so we cannot say how much of its gain comes from the history inputs.

---

## 9. Code: library versus our own

| Part | Library | Ours |
|---|---|---|
| Boosted trees, logistic regression, scaling, average precision | scikit-learn | |
| Rebuilding inputs as of a month | | SQL over validity intervals plus Python (`backend/ml.py:features`) |
| Follow-up and censoring | | `followup()`, about 12 lines of NumPy |
| Person-period table and negative sampling | | `Dataset.person_period()` |
| Hazards to survival curve | | `curve()`, 4 lines |
| C-index, censoring survival (discrete Kaplan–Meier), IPCW Brier | | `concordance()`, `censor_survival()`, `timing_metrics()` |
| Forecast storage with provenance hash | | `save_forecast()` |

`backend/timing.py` is 217 lines and `backend/ml.py` is 150. Survival libraries (lifelines, scikit-survival) were not used: they centre on continuous-time models, while ours is discrete monthly time with many tied event months, and the person-period approach reuses a well-tested classifier with fewer dependencies.

Training is run by `scripts/train_timing.py`, with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` on the small VM.

---

## 10. The app

React 19, React Router 7, Vite 7 and TypeScript 5.9 on the front end; FastAPI on the back end.

| Page | Path | Shows |
|---|---|---|
| Explore | `/` | Genes, release picker |
| Gene | `/gene.html` | Variants with each one's 3-month chance of change, sortable by chance |
| Variant | `/variant.html` | State as of any month, submissions, history, change events, the inline next-change forecast with "earlier forecasts and what happened", source agreement, and the **Submission connections** panel from Neo4j |
| Review queue | `/review-queue.html` | Ranked variants by chance of change, filters for gene and group, CSV export |
| Model checks | `/model-checks.html` | Method comparison; **measured results** (headline table, a row per test month, the data and split ranges, added 29 Nov 2026) |
| Release archive | `/releases.html` | Each release's counts, official agreement, manifest hash, service health and outbox |
| Earlier experiment | `/earlier-predictions.html`, `/earlier-checks.html` | Kept for reproducibility |

### Where Neo4j is used in the UI

Only in the variant page's "Submission connections" panel (`/api/variants/{id}/provenance`, a Cypher `MATCH (s:Submitter)-[a:ASSERTED]->(v:Variant ...)`), plus the health line. Two more graph endpoints exist with no UI: `/api/graph/changes` (changes by gene and lab over a release range) and `/api/variants/{id}/revisions-before-change` (labs that revised before a change). The panel's data could also come from PostgreSQL, so examiners may ask why a graph is needed. Show the graph directly in Neo4j Browser instead.

---

## 11. Deployment and operations

- Compose project `kerykeion` in `deploy/docker-compose.yml`, built from the root `Dockerfile`.
- The app publishes on the host's loopback (default port 11601) behind the operator's own reverse proxy and SSO, which are configured outside this repo.
- Databases publish on loopback only (PostgreSQL 11602, MongoDB 11603, Neo4j HTTP 11604, Bolt 11605) for SSH-tunnel access from DBeaver, Compass and Neo4j Browser. Neo4j advertises the tunnelled Bolt address so the Browser connects correctly.
- Memory limits: app 1 GB, PostgreSQL 768 MB, MongoDB 1 GB (512 MB was OOM-killed during projection replay; WiredTiger cache is 0.25 GB), Neo4j 1 GB (768 MB was OOM-killed; heap 256–384 MB, page cache 128 MB).
- Heavy jobs (imports, projection replay, training) run one at a time in the `worker` profile service, with a memory limit of about 2.5 GB.
- Secrets live only in `deploy/.env`, which is ignored by git. Never put them in frontend code.
- To redeploy: sync the repo to the server and run `docker compose up -d --build` in `deploy/`.
- The deployment VM has 2 vCPU and 11 GB RAM, with about 3.5 GB typically free and no swap.

### Accounts and email

- Email/password accounts with server-side sessions (12 hours, HttpOnly cookie) and six-digit reset codes that expire after 10 minutes.
- Reset email goes through any SMTP provider when `SMTP_HOST` is set; it is live with Gmail and an app password. SendGrid remains as a fallback. Logs never contain the password, code or recipient.
- Other options: Resend, Brevo, Mailgun, Postmark or Amazon SES, all through the SMTP settings.

---

## 12. Honest list: limits, oddities and mistakes

### Limits of the study

- Only 3 genes and 23 months (22 months of change history). The genes have expert panels, which may make their change behaviour unusual.
- Test months overlap. Later models train on outcomes that earlier test months are scored on. This is correct (it was the past by then), but the six test months are not independent experiments.
- Later test months have short follow-up, so averages cover 5 months (C-index) or 4 months (3-month metrics), not 6.
- Exact-month timing is not better than the baselines.
- No feature importance or ablation for the timing model.
- One real change appears as several training rows; rows are not independent.
- The target is ClinVar's summary group, not biological truth. A change can come from a new lab joining (often V → C), not from new evidence.
- About 547 variant-months in the earlier experiment did not match ClinVar's official summary group when reconstructed.

### Oddities noticed but not investigated

- No variant had 2 review stars in the Nov 2026 state (0 stars 3,044; 1 star 30,254; 3 stars 7,811), even though the star mapping has a 2-star rule. This may be a wording mismatch in the archive's review-status text.
- Neo4j has 41,061 variants and 22 releases, against 41,138 and 23 in PostgreSQL. This may be because the projection only creates nodes that have submissions or changes; not checked.
- The `past_changes` input counts only changes between consecutive months (`b.release_id == a.release_id + 1`). A change across a month where the variant was missing is not counted.

### Things that were wrong at some point and were fixed

- The demo script said the 42% top-5% result was "on six held-out months". It covers four (May–Aug 2026). Corrected.
- The Model checks page said "six later starting months" without noting the shorter follow-up. Updated, and the measured results section was added.
- Earlier drafts said ClinVar Miner "does not reconstruct past months", recommended 16 GB RAM, and made loose statements about intervals. Removed or made precise, because they could not be backed up.
- A MongoDB count briefly used `estimatedDocumentCount`, which was stale. Now uses `countDocuments`.
- MongoDB and Neo4j were OOM-killed during projection replay at lower memory limits. The limits were raised.

### Not done

- **2023–2024 history.** All 24 monthly files exist on NCBI, and `scripts.expand_history` can build a separate research schema (`research_history_2023_v1`). It needs all 47 months re-downloaded, the training code pointed at the new schema, and namespaced feature caches. Estimate: 15 or more hours of machine time plus a day of code and checking. Any retrained model tested again on May–Oct 2026 would be a retrospective check, since those months have already been examined.
- **December 2026 archive:** not yet published by NCBI. When it is, import it with `docker compose run --rm worker python -m scripts.backfill 2026-12` and retrain with `python -m scripts.train_timing`; the November 2026 forecast then gets its first month of outcomes.
- **More genes:** see section 6.
- **A UI panel for the graph-only queries.** The endpoints exist; the UI does not use them.
- **The database-backed auth tests** were not re-run after the SMTP change; the sender's unit tests were.
- **In the report:** names, USNs, guide, acknowledgement and appendix screenshots, and the template's certificate year (it says 2024–2025 while the cover says 2025–2026).

---

## 13. For a presentation

The demo runs about 20 minutes:

1. **The problem (about 6 min):** background on variants and labels, then one paper per part of the problem (section 3).
2. **Live walkthrough (5 min):** variant 267716; show it in May 2026, show the change in June, show the forecast that ranked it in the top 1%.
3. **Database and system (4 min):** architecture, ER diagram, time intervals, normalisation, data flow. Show the tables in DBeaver, the graph in Neo4j Browser and the evidence in Compass.
4. **The model (about 6 min):** survival framing, inputs, learner, why the C-index, results, what is new, limits.

Lines worth reusing:

- "One row in ClinVar is not a patient. It is one DNA change, and the opinions of every lab that has seen it."
- "Labs re-check all the time: thirty-two thousand updates in under two years. But 95% of those updates kept the same answer."
- "We don't ask 'will it change, yes or no?'. We ask 'what is the chance it changes next month, if it hasn't yet?', month by month."
- "The machine-learning engine is off the shelf. What we built is everything around it: rebuilding the past correctly, turning it into a survival problem, and scoring it fairly."

What is new:

1. **A new target:** the timing of the database's next change, not the variant's true class.
2. **Release-faithful data:** every input rebuilt as it stood at that month and enforced by the schema, so no future data leaks in.
3. **Survival framing for ClinVar:** censoring and reversals handled correctly.
4. **Accountability:** every forecast is stored and later shown beside what happened.

Likely questions:

- *Isn't this ClinVar Miner?* ClinVar Miner browses and filters submissions and conflicts. Kerykeion rebuilds every variant's state in every monthly release, stores each change as an event, and forecasts the next one.
- *Why only three genes?* They have expert panels (ENIGMA for BRCA1/2, ClinGen for TP53), so their history is well curated. Adding genes is a full rebuild (section 6).
- *Why is average precision so low?* Only about 0.3% of variants change in a month. Compare it with that base rate.
- *Which inputs matter most?* Not measured. That is an honest gap.

---

## 14. References

1. Richards S. et al. Standards and guidelines for the interpretation of sequence variants. Genet Med 17(5):405–424, 2015. PMC4544753
2. Mersch J. et al. Prevalence of variant reclassification following hereditary cancer genetic testing. JAMA 320(12):1266–1274, 2018. PMC6233618
3. Davidson A. L., Kondrashova O., Leonard C. et al. Analysis of hereditary cancer gene variant classifications from ClinVar indicates a need for regular reassessment of clinical assertions. Hum Mutat 43(12):2054–2062, 2022. PMID 36095262
4. Zukin E., Culver J. O. et al. Clinical implications of conflicting variant interpretations in the cancer genetics clinic. Genet Med 25(7):100837, 2023. PMC10416421
5. Deignan J. L. et al. Points to consider in the reevaluation and reanalysis of genomic test results. Genet Med 21(6):1267–1270, 2019. PMC6559819
6. Henrie A. et al. ClinVar Miner. Hum Mutat 39(8):1051–1060, 2018. PMC6043391
7. Favalli V. et al. The RENOVO algorithm. Am J Hum Genet 108(4):682–695, 2021. PMC8059374
8. Bonetti E., Tini G., Mazzarella L. Accuracy of RENOVO predictions on variants reclassified over time. J Transl Med 22:713, 2024. PMC11293099
9. Li W. et al. From text to translation: using language models to prioritize variants for clinical review. medRxiv 2024. PMC11722495
10. Landrum M. J. et al. ClinVar: improving access to variant interpretations and supporting evidence. Nucleic Acids Res 46(D1):D1062–D1067, 2018. doi:10.1093/nar/gkx1153
11. McKenna A. et al. The Genome Analysis Toolkit. Genome Res 20(9):1297–1303, 2010. doi:10.1101/gr.107524.110
12. Li M. M. et al. Standards and guidelines for the interpretation and reporting of sequence variants in cancer. J Mol Diagn 19(1):4–23, 2017. doi:10.1016/j.jmoldx.2016.10.002
13. Tavtigian S. V. et al. Modeling the ACMG/AMP variant classification guidelines as a Bayesian classification framework. Genet Med 20(9):1054–1060, 2018. doi:10.1038/gim.2017.210
14. Findlay G. M. et al. Accurate classification of BRCA1 variants with saturation genome editing. Nature 562:217–222, 2018. doi:10.1038/s41586-018-0461-z
15. Spurdle A. B. et al. ENIGMA: evidence-based network for the interpretation of germline mutant alleles. Hum Mutat 33(1):2–7, 2012. doi:10.1002/humu.21628
16. Singer J. D., Willett J. B. It's about time: using discrete-time survival analysis to study duration and the timing of events. J Educ Stat 18(2):155–195, 1993. doi:10.3102/10769986018002155
17. Harrell F. E. et al. Evaluating the yield of medical tests. JAMA 247(18):2543–2546, 1982. doi:10.1001/jama.1982.03320430047030
18. NCBI ClinVar monthly archives: https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/archive/
