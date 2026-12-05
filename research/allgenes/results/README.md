# All-gene study: results (6 December 2026)

These are the final results of the all-gene run. They cover 4.6 million variants in 20,251 genes, tested on Jan–Sep 2026. The development genes (BRCA1, BRCA2, TP53 plus a random 10%) are excluded from every number here. Method: `docs/ALL_GENES.md`. Code: the scripts in this folder's parent.

## Final model
- The 21 features (current label, current evidence, change history) plus 14 variant facts (variant type, consequence, number of conditions).
- History features look back at most 6 months (see "Changes to the frozen plan").

## Table 1 (95% intervals from a 200-rep gene-cluster bootstrap)

| Method | C-index (Uno) | AUC, 3 months | Lift over random, 3 months | Changes caught in top 5% |
|---|---|---|---|---|
| No skill (constant) | 0.500 | 0.500 | 1.0× | 5.0% |
| Current label only | 0.589 (0.582–0.597) | 0.608 (0.600–0.617) | 1.8 (1.7–1.9)× | 15.2% (14.1–16.5%) |
| Logistic regression, same features | 0.666 (0.656–0.675) | 0.672 (0.661–0.683) | 3.5 (3.2–4.0)× | 22.8% (21.7–24.0%) |
| Boosted, 35 features without variant facts | 0.691 (0.683–0.697) | 0.702 (0.693–0.710) | 4.7 (4.0–5.5)× | 23.7% (22.6–24.9%) |
| **Final model** | **0.786 (0.780–0.791)** | **0.789 (0.783–0.795)** | **5.0 (4.6–5.4)×** | **27.5% (26.5–28.7%)** |

## Other results
- **Feature removal** (`final_ablation.json`): top-5% catch and C-index after removing each group.

  | Removed | Top-5% catch | C-index |
  |---|---|---|
  | Nothing (final model) | 27.5% | 0.786 |
  | Current evidence | 24.3% | 0.772 |
  | Variant facts | 26.5% | 0.686 |
  | Current label | 27.8% | 0.785 |
  | Change history | 27.9% | 0.787 |

  Removing the current label or change history costs nothing.
- **Unseen genes** (`final_unseen.json`): across 5 gene groups, a model that never saw a group's genes is within 1 point of top-5% catch and 0.003 of C-index of one that did. The model is not gene-specific.
- **Bulk vs evidence-driven changes** (`bulk_split_1000.json`, check at 300: `bulk_split_300.json`).
  - **Bulk** means the change came from a lab that drove 1,000 or more label changes that month. The threshold is the 99th percentile of submitter-months, set before looking at any score.
  - **Top-5% catch for the final model:** evidence-driven 27.7%, bulk 26.7%, no new submission 44.2%, all changes 27.5%.
  - **Bulk updates are ~2/3 of 2026 changes.** The model catches them about as well as the rest, because the labs re-review the same disputed variants the model flags.
- **Where it works and where it doesn't** (`breakdown.md`, `breakdown.json`): top-5% catch by starting label, review stars, number of submitters, consequence, variant type, gene size, and the best and worst of the 402 genes with 50+ changes.
  - Strongest on disputed variants: conflicting 39%, uncertain 34%, 5+ submitters 67%.
  - Weakest on changes to established pathogenic/benign labels (11–12%), on missense variants (21%), and on a few cancer genes (RUNX1, ABL1, ASXL1: 2–4%).
- **What explains the misses** (`explain.json`; full write-up in `ANALYSIS.md`):
  - 77% of changes are a variant becoming conflicting; 71% are triggered by a first submission from a lab.
  - The hardest case is a single-submitter variant getting its first second opinion: 42% of changes, catch 20%.
  - RUNX1 is expert-panel re-curation. ABL1 and ASXL1 are first dissenting calls from bulk labs.
  - The top-5% list is 95% stable month to month.
- **Monthly change rates** (`monthly_change_rates.json`): five months exceed 5× the median.
  - Feb 2023, Mar 2024 and Mar 2025: Invitae / Labcorp bulk re-submissions.
  - Oct 2026: Blueprint Genetics bulk re-submission.
  - Apr 2023: ClinVar relabelled ~3,700 BRCA2 variants from uncertain to conflicting.
  - None reverses the next month, so all were kept as real changes.

## Changes to the frozen plan (disclose in the paper)
- **The history window was added after the frozen plan.**
  - Our archive starts in Jan 2023, so uncapped "months in ClinVar" and "months since last change" tracked the calendar, not the variant. The final feature-removal run showed this: removing history *raised* the top-5% catch.
  - Fix: every history feature looks back at most K months. K was chosen on development genes only, with a rule fixed before running (`history_window_decision.json`): 6 months.
  - The final runs were then repeated. The earlier results are in `superseded_uncapped_history/`.
- **Variant facts:** the rule decided in advance (add them only if both C-index and top-5% catch improve on development genes) said "no" with the flawed history features and "yes" after the fix (`feature_decision.json`).

## Files
- `ANALYSIS.md`: interpretation, the miss analysis, what goes in the paper, and next steps. **Start here for the "so what".**
- `PAPER_METHODS.md`: draft Methods section.
- `VENUES.md`: conferences and journals, with deadlines as of December 2026.
- `figures/`: Table 1 (`table1.csv`, `table1.md`) and Figures 1–5 as PNG and PDF.
  - Figure 1: study design. Figure 2: change curves by starting label. Figure 3: gain curve. Figure 4: feature removal and SHAP. Figure 5: unseen genes and C-index within each starting label.
  - Each figure also has its numbers in a `figN_values.json` file.
  - `CAPTIONS.md` has a draft caption and a plain-language reading for Table 1, each figure, and the two supplementary analyses.
- `dev_*.json`: development-only checks. Internal; not results.
- Per-variant test scores (8.6 GB) stay on the external drive, not in Git.
