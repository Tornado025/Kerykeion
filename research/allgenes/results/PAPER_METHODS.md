# Methods (draft for the paper)

Paper-ready prose for the Methods section. Numbers match `docs/ALL_GENES.md` and the JSON files in this folder. Reporting follows TRIPOD+AI. Where the plan changed after it was frozen, the text says so (last subsection).

---

## Data

We used 48 consecutive monthly releases of ClinVar (January 2023 to December 2026). From each release we read two files:
- `variant_summary`: one row per variant, including the aggregate classification and review status;
- `submission_summary`: one row per submitted record (SCV), including the submitter, its classification and its date last evaluated.

Free text was dropped at download time. HGVS names were reduced to a coarse molecular consequence, and condition lists to a count. Every release was checked for integrity and row counts (0 malformed rows in all 48). No variant was removed at this stage except rows not on GRCh38.

## Cohort

At each prediction month, the cohort is every germline variant on GRCh38 that maps to a single gene and whose aggregate classification falls into one of four groups:
- **P:** pathogenic or likely pathogenic;
- **V:** uncertain significance;
- **B:** benign or likely benign;
- **C:** conflicting classifications.

Variants whose classification is "not provided", drug response, risk factor, association, protective or other (group O) are not used as starting points, because a first move out of O is usually the first real assessment rather than a reclassification. A move *into* O does count as a change. In December 2026 the cohort held about 4.6 million variants in 20,251 genes.

## Outcome

The outcome is the first month in which a variant's group differs from its group at the prediction month. Follow-up stops at the first change, after six months, at the last available release, or when the variant leaves ClinVar. Stopped follow-up is treated as censored, never as "no change".

## Features

Features are computed only from releases up to and including the prediction month. There are 35:
- **Label (5):** one indicator each for P, V, B, C, O.
- **Current evidence (12):** review stars; number of submitters; number of submissions; counts and shares of pathogenic, uncertain and benign submissions; submissions per submitter; log counts.
- **Change history (4):** months observed, past changes, months since the last change, and changes per month observed. Each looks back at most 6 months.
- **Variant facts (14):** coarse consequence (8 indicators), variant type (5 indicators) and number of linked conditions.

No gene identity is used.

## Model

We fit a discrete-time survival (landmark) model. Each (variant, prediction month, months ahead *k* = 1…6) at risk is one row. The target is whether the change happens in month *k*, given none before.

The classifier is gradient-boosted trees (scikit-learn `HistGradientBoostingClassifier`; 100 iterations, 7 leaves, at least 150 rows per leaf, L2 penalty 30, learning rate 0.05) with *k* as an extra input. Settings were fixed in advance and not tuned.

Sampling: all rows with a change are kept; rows without a change are sampled at 0.5% and given weight 200, which preserves the true rate. The monthly hazards are chained into the probability of a change within *k* months. Variants are ranked by the 3-month probability.

## Training and calibration over time

For a prediction month *c*:
- the model is trained on prediction months up to *c*−4, with outcomes cut at *c*−3;
- a Platt (logistic) rescaling is then fitted on prediction months *c*−3 to *c*−1;
- it then predicts at *c*.

No information from after *c* reaches the prediction. The model is refitted for every test month.

## Development and test split

Every method choice was made on a development set and never on test data:
- **Development genes:** BRCA1, BRCA2, TP53, plus a random 10% of the remaining genes drawn within gene-size deciles. That is 2,024 genes, about 10% of variants.
- **Development months:** January to September 2025, with outcomes read only up to December 2025.
- **Test set:** all other genes, at the 9 prediction months January to September 2026, with 3-month outcomes up to December 2026. Development genes are excluded from every reported number.

## Comparisons

We compared five methods:
1. **Constant:** no skill.
2. **Change rate of the current group:** equivalent to a first-order Markov chain over groups, as in Ruscheinski et al. (2023).
3. **Logistic regression:** the same 35 features, standardised.
4. **Boosted trees on 35 features without variant facts:** the original feature set from the three-gene system, with gene indicators removed.
5. **The final model.**

## Metrics

Four headline metrics are averaged over the 9 test months:
- **Uno's concordance index (C-index):** at a 6-month horizon, adjusted for censoring;
- **AUC:** for a change within 3 months;
- **Lift:** average precision for a change within 3 months divided by the base rate;
- **Top-5% catch:** the share of 3-month changes found among the 5% of variants with the highest predicted risk. Variants tied at the cut-off are counted pro rata, so a constant score gives exactly 5%.

95% intervals come from 200 bootstrap resamples of genes (cluster bootstrap), with all months of a gene resampled together.

## Interpretation and robustness

**Feature groups.** The model was retrained with each feature group removed, and we report the change in C-index and top-5% catch. SHAP values were computed for the last test month on a 60,000-variant sample.

**Unseen genes.** Test genes were split into 5 random groups. For each group, the model was trained once with and once without that group's genes, then scored on that group (prediction months January, May and September 2026).

**Subgroups.** Top-5% catch was computed within subgroups: starting group, review stars, number of submitters, consequence, variant type, gene size and individual genes. One ranking over all variants was used throughout, as a curator would use it.

**Bulk re-submissions.** A change was labelled *bulk* if a new or edited submission for that variant in the change month came from a submitter responsible for at least 1,000 label changes that month. That threshold is the 99th percentile of submitter-months and was fixed before any score was looked at; 300 was used as a sensitivity check. A change with no new or edited submission was labelled *no new submission*. All others were labelled *evidence-driven*.

**Who triggered each change.** For each change we also recorded:
- whether it came from a submitter new to the variant, a revision by an existing submitter, or no submission change;
- whether the variant reached expert-panel or practice-guideline review in that month;
- the variant's ClinVar allele origin;
- the from-to transition.

## Changes to the pre-specified plan

The plan was frozen before the final runs. It changed after freezing in two ways.

**1. History window.** The first feature-removal run on test data showed that removing change history *raised* performance. The cause was left truncation: our archive begins in January 2023, so "months observed" and "months since last change" mostly measured time since January 2023. Their values at test time were outside the range seen in training.
- We capped every history feature at a window of K months.
- K was chosen on the development set only, by a rule written before running: highest top-5% catch, with ties within 0.5 points broken by C-index. The candidates were 6, 12 and 24 months and no cap. The rule chose 6 months.
- All final analyses were then repeated. The earlier results are reported in the supplement.

**2. Variant facts.** The pre-specified rule was to add them only if both the development C-index and the development top-5% catch improved. With the flawed history features the rule said "no". After the fix it said "yes": C-index 0.708 → 0.811, catch 29.3% → 31.0%. The same rule and the same data were used both times.

## Software and availability

Python 3, NumPy, pandas and scikit-learn. Uno's C-index was computed with an exact O(n log n) implementation, checked against scikit-survival. Code is in `research/allgenes/` of the project repository. ClinVar releases are public from the NCBI FTP archive.
