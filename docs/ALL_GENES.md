# All-gene study: methodology, decisions and status

Status as of 6 December 2026: **final results are in** (`research/allgenes/results/`, summary in Section 8). This is the reference for the conference paper. It supersedes the "40 genes, deferred" plan in the root README and `docs/HISTORICAL_EXPANSION.md`.

**In one sentence:** each month we take everything ClinVar has published so far, describe every variant by its current label, the evidence behind it and its recent history, and train a survival model to estimate how likely its classification is to change in each of the next six months. We validate this by replaying it month by month through 2026 on genes that played no part in developing the method.

---

## 1. What changed and why

| | Three-gene app (until now) | All-gene study (now) |
|---|---|---|
| Genes | BRCA1, BRCA2, TP53 | Every gene with single-gene germline GRCh38 variants (~4.6 million variants in December 2026) |
| Months | Jan 2025 – Nov 2026 (23) | Jan 2023 – Dec 2026 (48) |
| Label | Reconstructed from lab submissions | ClinVar's official germline label |
| Starting cohort | All groups | P, V, B, C only (start group O excluded) |
| Features | 38, including gene flags | 35, no gene flags: 21 + 14 variant facts; history looks back 6 months (Sections 2 and 2a) |
| Model | Boosted discrete-time hazard | **Unchanged** |
| Role of the three genes | The whole dataset | Part of the development set; never in the paper's results |

The model, its training and its calibration protocol are unchanged. Only its inputs, the label source and the cohort were decided again, on development data, before any final result was seen.

---

## 2. The methodology (frozen)

1. **Data.** 48 monthly ClinVar archive releases (January 2023 – December 2026): `variant_summary` (one row per variant, including the official label) and `submission_summary` (one row per lab submission).
2. **Cohort.** Germline variants on GRCh38 that map to a single gene and currently hold a pathogenicity classification: P (pathogenic or likely pathogenic), V (uncertain significance), B (benign or likely benign) or C (conflicting). Variants in group O ("not provided", "drug response", "risk factor", "association", "protective", "other") are not used as starting points. A change from O is usually the first real assessment arriving, not a reclassification. A variant moving *into* O still counts as a change.
3. **Outcome.** The first month in which the variant's group differs from its group at the prediction month. Follow-up stops at the first change, at six months, at the last release, or when the variant disappears from ClinVar. Stopped follow-up is censored, never counted as "no change".
4. **Prediction design.** Discrete-time survival (landmark) model. At every prediction month, for every variant: the probability of changing in month 1, 2, ..., 6, each given no change before it. Chaining these gives P(change within *k* months). Sorting by the 3-month probability gives the review queue.
5. **Features.** 35 numbers, computed only from releases up to the prediction month (the 21 below plus the 14 variant facts added by the rule; see 2a):
   - **Label (5):** one flag each for P, V, B, C, O.
   - **Current evidence (12):** review stars; number of labs; number of submissions; counts and shares of pathogenic, uncertain and benign calls; submissions per lab; log counts.
   - **Change history (4):** months observed, past changes, months since the last change, changes per month observed. Each looks back at most 6 months (see 2a).
   - **Variant facts (14):** coarse consequence (8 flags), variant type (5 flags), number of linked conditions.
6. **Model.** Gradient-boosted decision trees (scikit-learn `HistGradientBoostingClassifier`, fixed settings: 100 rounds, 7 leaves, minimum 150 rows per leaf, L2 30, learning rate 0.05) predicting the monthly change probability from the features plus "months ahead". All change months are kept for training; 0.5% of no-change months are sampled and weighted ×200, so the true rate is preserved.
7. **Calibration.** For prediction month *c*: train on prediction months up to *c*−4 with outcomes cut at *c*−3; fit a Platt (logistic) rescaling on months *c*−3 to *c*−1. No information after *c* is used.
8. **Validation.**
   - *Over time:* rolling prediction months in 2026, each refitted on past data only.
   - *Over genes:* every choice in this document was made on a development set (BRCA1, BRCA2, TP53 and a random 10% of the other genes, drawn so small and large genes are both represented). The development set is excluded from every reported result.
   - *Unseen genes:* genes are split into five groups; train on four and test on the fifth.
9. **Metrics.** Four headline numbers, each with a 95% bootstrap interval:
   - Uno's C-index (censoring-adjusted ordering, 0.5 is random);
   - AUC at 3 months;
   - average precision at 3 months, reported as lift over the base rate (1× is random);
   - share of 3-month changes caught by reviewing the top 5% (5% is random).

   Calibration, Brier score and decision curves are reported in the supplement only.
10. **Comparisons.** Constant rate; rate by current group (equivalent to a first-order Markov chain, the approach of Ruscheinski et al. 2023); logistic regression on the same features as the final model; boosted trees on the 35 original app features without gene flags (no variant facts); and the final model.
11. **Interpretation.** SHAP values on held-out months, observed change rates by key feature, and retraining with feature groups removed.

**Decided on development data, by a fixed rule:** three variant facts available only in the all-gene files: coarse consequence (missense, nonsense, frameshift, splice/intronic, synonymous and so on), variant type, and number of linked conditions. They were to be added only if, on the development genes and development months, they improved both the C-index and the top-5% catch. With the 6-month history window they did: C 0.708 → 0.811, catch 29.3% → 31.0%. **Added.**

### 2a. Changes after freezing (disclose in the paper)

1. **History window.** The final feature-removal run showed that removing change history *raised* the top-5% catch (24.2% → 27.6%). Cause: the archive starts in January 2023, so "months observed" and "months since the last change" mostly counted months since January 2023. They followed the calendar, not the variant, and test months saw values training rarely saw (median 36 at the first test month vs 12 a year into training).
   - **Fix:** every history feature looks back at most K months.
   - **Choosing K:** decided on development genes only, by a rule fixed in code before running: highest top-5% catch, ties within 0.5 points broken by C-index. Windows of 6, 12 and 24 months gave 29.3%, 29.4% and 28.4% (uncapped 28.5%), so 6 months (C 0.708 vs 0.703).
   - **Rerun:** the variant-facts rule and all final runs were repeated with the fix. The earlier results are kept in `research/allgenes/results/superseded_uncapped_history/`.
2. **Variant facts** flipped from "not added" (with the flawed history features: C rose but the catch fell 28.5% → 27.2%) to "added" after the fix. Same rule, same development data.
3. **Change-rate spikes were kept.** The build's safety check flagged five months above 5× the median change rate.
   - Four are single labs re-submitting in bulk: Invitae/Labcorp ×3 and Blueprint Genetics.
   - April 2023 is ClinVar relabelling ~3,700 BRCA2 variants from uncertain to conflicting.
   - None reverses the next month, so they are real label changes and stay in.

---

## 3. Data pipeline

ClinVar publishes each month as whole-database files (about 0.86 GB per month for the pair), with no per-gene download. The workstation's connection to NCBI was too slow (about 0.5–3 MB/s), so:

1. **Server** (`research/allgenes/vm/run.sh`, `vm/shrink.py`): downloads each month newest-first at about 5 MB/s. It shrinks the month in a throwaway container using the existing app image (1.8 CPU, 1.5 GB memory, no network) and deletes the raw files, holding at most two raw months at once.
   - The shrink keeps every GRCh38 variant row and every submission row, dropping only free text.
   - Long fields become small codes: the HGVS name becomes a coarse consequence, and the condition list becomes a count.
   - A receipt per month records the raw SHA-256, size, Last-Modified date, row counts and malformed-row count.
   - December 2026: 4.64 million GRCh38 variants and 6.90 million submissions, 0 malformed rows, 143 MB after shrinking.
2. **Workstation** (`research/allgenes/pull.sh`): pulls each finished month to the external SSD, checks gzip integrity, then frees the server's copy. Requires `ALLGENES_VM` and `ALLGENES_VM_DIR`.

This step makes no modelling choices: no variant or submission is filtered except non-GRCh38 rows. Each month takes about 3.5–4 minutes end to end. The 48 months need about 3 hours and about 7 GB on the SSD.

---

## 4. Development results (internal only, never in the paper)

Three-gene data, 7 prediction months (origins 14–20), boosted model unless stated. Lift is average precision at 3 months divided by the base rate (about 0.3%).

**Decisions:**

| Question | Evidence | Decision |
|---|---|---|
| Does the model beat the group rate? | Group rate: C 0.73, top-5% catch 19%. Boosted: C 0.85, catch 36% | Keep the model |
| Gene flags? | With: C 0.832. Without: C 0.834, slightly better lift | Drop them |
| Official vs reconstructed label? | C 0.833 vs 0.834 | Official label |
| Start group O? | Excluding it raises the top-5% catch from 30% to 37% and removes a BRCA1 artefact (below) | Exclude |
| Which feature groups? | See the next table | Label + evidence + change history (21) |

**Feature groups** (official label, O excluded):

| Inputs | C-index | Lift | Top-5% catch |
|---|---|---|---|
| Label + evidence | 0.839 | 5.1× | 31% |
| + change history (**selected, 21 features**) | **0.848** | **8.7×** | **36%** |
| + submission activity instead | 0.839 | 5.5× | 35% |
| + evaluation age instead | 0.832 | 4.9× | 30% |
| All but gene (35 features) | 0.842 | 9.0× | 35% |
| Logistic regression, 21 features | 0.773 | 4.5× | 25% |
| Group rate (Markov) | 0.730 | 2.4× | 19% |

**Unseen genes** (official label, O excluded, 21 features): top-5% catch when the gene was in training vs never seen.

| Gene | Seen | Never seen |
|---|---|---|
| BRCA1 | 45% | 44% |
| BRCA2 | 38% | 38% |
| TP53 | 18% | 15% |

With O included, BRCA1 had dropped from 33% to 13% when unseen. Its 2,064 O-group variants (BRCA2 has 48) were the cause, not gene identity.

---

## 5. What the model looks at

Observed 3-month change rates (development data, O excluded, no model involved), which agree with the SHAP ranking:

- **Label:** uncertain 0.81%, conflicting 0.31%, benign 0.17%, pathogenic 0.05%.
- **Review level:** expert panel (3 stars) 0.01%; single lab (1 star) 0.37%.
- **Mix of lab opinions:** the share of uncertain and benign calls is the second-strongest input. It matters in combination with the label, an interaction logistic regression cannot represent.
- **Recent movement:** changed in the last 0–2 months, about 0.9%; 12+ months ago, 0.27%. One past change, 0.59%; two or more, about 1%.
- **New variants:** under 3 months in ClinVar, about 1%; established, 0.29%.

Mean |SHAP| ranking (one month): uncertain label, uncertain share, benign share, months since last change, stars, pathogenic label, number of labs.

**What this adds over the obvious rule.** The label alone gives C 0.73 and a 19% catch. Current evidence takes the C-index to about 0.84. Change history nearly doubles the top-of-list lift, from 5× to 8.7×: this is the time-aware contribution.

**Caveat (resolved).** "Months observed" reflected where the data window starts. In the all-gene run this became a real problem and was fixed with a 6-month window (Section 2a). In the final model, change history adds nothing beyond current evidence and variant facts.

---

## 6. The paper: one table, five figures

| Item | What it shows | Why it is there |
|---|---|---|
| Table 1 | Four headline metrics × five methods, with 95% intervals | The single answer to "does it work?" |
| Fig. 1 Study design | Timeline of training, calibration and test months; cohort counts | Shows no future information leaks in |
| Fig. 2 How often labels change | Kaplan–Meier cumulative change over 6 months, by starting group | The problem and the base rates, with censoring handled (earlier studies report means) |
| Fig. 3 Gain curve | Share of changes caught vs share of variants reviewed, all methods | The most intuitive view of usefulness |
| Fig. 4 What drives predictions | Performance lost when each feature group is removed, plus SHAP | Which features matter and why |
| Fig. 5 Generalisation | Performance on unseen vs seen genes, and by starting group | Whether the model depends on gene identity |

Reporting follows TRIPOD+AI (Collins et al., BMJ 2024). Related work: Davidson et al. 2022 (*Hum Mutat*; 0.6–6.4% of hereditary cancer variants change between semi-annual releases); Ruscheinski et al. 2023 (Markov chains over ClinVar histories); Harrison & Rehm 2019; RENOVO (2021) and later sequence-based VUS classifiers, which predict *what* a variant becomes, not *when* it changes; Clinotator (rule-based re-review priority). No published model we found uses ClinVar's own submission history to predict when the next change happens.

---

## 7. From study to running system

The paper validates a procedure; the deployed model is that procedure run on the latest month. Each new monthly release:

1. fetch and shrink the month;
2. update every variant's label history and recompute the features;
3. retrain with the same recipe (minutes);
4. score every variant: a 6-month change curve and a ranked queue;
5. check last month's predictions against what happened and log running accuracy.

The production model trains on all genes; the development exclusion applies only to evaluation.

### The app stays a small-panel demo (decided 5 December 2026)

The all-gene study is a research pipeline, not an app import. The app keeps its finalized table design and the three genes, plus a few small, recognisable disease genes to fill out the home page (chosen from the all-gene variant counts).

Why not import every gene into the app: with the current design, every table stored per month would need about 350–450 GB. Measured per-row sizes on 5 December 2026: the three-gene app uses 4.3 GB in PostgreSQL, two thirds of it the old fixed-window experiment, plus 0.9 GB in MongoDB and 0.6 GB in Neo4j. A leaner all-gene design would need about 90 GB plus about 8–12 GB more server memory, but it requires table changes, which are out of scope.

A few small genes totalling about 2,000–5,000 variants add well under 1 GB. The app model's gene flags (`gene_BRCA1` and so on) cover only the three genes. Adding genes therefore means retraining the app model, either with new flags or without gene flags. The development tests showed gene flags make no difference. Features are stored as JSON, so no table changes.

---

## 8. Final results (summary)

Jan–Sep 2026, 20,251 genes, development genes excluded; 95% intervals from a 200-rep gene-cluster bootstrap. Full tables, figures and captions are in `research/allgenes/results/`.

| Method | C-index | Lift, 3 months | Top-5% catch |
|---|---|---|---|
| No skill | 0.500 | 1.0× | 5.0% |
| Current label only | 0.589 (0.582–0.597) | 1.8× | 15.2% |
| Logistic regression | 0.666 (0.656–0.675) | 3.5× | 22.8% |
| Boosted, 35 app features | 0.691 (0.683–0.697) | 4.7× | 23.7% |
| **Final model** | **0.786 (0.780–0.791)** | **5.0×** | **27.5% (26.5–28.7%)** |

- **Feature removal.**
  - Removing current evidence lowers the catch to 24.3%.
  - Removing variant facts lowers the C-index to 0.686.
  - Removing the label or change history costs nothing.
- **Unseen genes:** within 1 point of seen genes in all 5 folds. The model is not gene-specific.
- **Bulk re-submissions** are ~2/3 of 2026 changes and are caught about as well as evidence-driven changes (26.7% vs 27.7%).
- **Strongest on** disputed variants: conflicting 39%, uncertain 34%, 5+ submitters 67%.
- **Weakest on** changes to established pathogenic/benign labels (11–12%), on missense variants (21%), and on a few cancer genes.

---

## 9. Status and next steps

- [x] Development experiments on three genes; methodology frozen (Sections 2 and 4).
- [x] Server download and shrink of all 48 months (finished 20:49 IST, 5 December 2026).
- [x] All-gene state and feature builder (from the monthly files).
- [x] Development test of consequence, variant type and condition count (fixed rule): added.
- [x] Final run: five methods over 2026 prediction months, unseen-gene folds, ablations, SHAP, bootstrap intervals.
- [x] Table 1 and Figures 1–5 with draft captions (`research/allgenes/results/CAPTIONS.md`).
- [x] Secondary analyses: bulk vs evidence-driven changes; where the model works and where it doesn't (`breakdown.md`).
- [x] Methods write-up for the paper (`research/allgenes/results/PAPER_METHODS.md`).
- [x] Weakest genes explained: RUNX1 is expert-panel re-curation; ABL1 and ASXL1 are first dissenting calls from bulk labs (`results/ANALYSIS.md`).
- [x] Interpretation, paper content, venues and next steps (`results/ANALYSIS.md`, `results/VENUES.md`).
- [ ] Write results and discussion; choose a venue (suggested: ACM BCB or AMIA about March 2027, then an ASHG abstract in June).
- [ ] Optional robustness check: sampling rate 2.5% instead of 0.5%.
- [ ] Add a few small genes to the app (same tables); retrain the app model.

Code is in `research/allgenes/`. Data, intermediate files and reports live on the external SSD (`ALLGENES_DATA`, default `/Volumes/SamsungSSD/kerykeion-allgenes`) and are not committed.
