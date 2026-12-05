# All-gene run: live tracker

Last updated: **Sun 6 Dec 2026** (all steps done)
**Status: done.** Final results, captions and updated methodology committed and pushed. Start at `research/allgenes/results/README.md`.

## Today's work

| # | Step | Status | Notes |
|---|---|---|---|
| 1 | 3-gene development tests | ✅ Done | Gene flags dropped, official label, start group O excluded, 21 features. See `docs/ALL_GENES.md` |
| 2 | Methodology frozen and documented | ✅ Done | Pushed to the PR branch (commit 382b2eb) |
| 3 | Download all 48 months (server → SSD) | ✅ 48 / 48 | Finished 20:49 (4.5 GB) |
| 4 | Parse each month as it lands | ✅ 48 / 48 | Finished 20:50 |
| 5 | Builder, training and figure code | ✅ Written | Metrics checked against scikit-learn: exact match. Figure layout reviewed on smoke output (label overlaps fixed, plain-language feature names) |
| 6 | Smoke test of the whole chain (Apr–Dec 2026 only) | ✅ Passed | Build → training → Table 1 → Figures 1–5 all ran. Found and fixed one metric bug (below) |
| 7 | Build labels, history and features (all 48 months) | ✅ Done | Build took 6 min. Spike check paused it; spikes reviewed and accepted (see below). Training cache built 21:01–21:07 |
| 8 | Development runs: history window choice, baselines, variant-facts rule (redone with the fix) | ✅ Done | ~10 min |
| 9 | Final runs: Table 1 methods, feature-group removal, unseen genes | ✅ Done | ~45 min |
| 10 | Table 1 with 95% intervals, Figures 1–5 | ✅ Done | Plain-language method and feature names in Table 1 and Figures 3–4 |
| 11 | `results/` folder in the repo: Table 1, Figures 1–5 (PNG + PDF), all summary numbers; commit and push | ✅ Done | Commit 4052978 |
| 12 | Where it works and where it doesn't: catch rate by gene, gene size, starting label, review stars, number of submitters, variant type and consequence, and the bulk-relabelling months | ✅ Done | `results/breakdown.md`; bulk split in `results/bulk_split_1000.json` |
| 13 | Captions and explanation of each figure | ✅ Done | `results/CAPTIONS.md` |
| 14 | Update `docs/ALL_GENES.md` to the final method (6-month history, variant facts) | ✅ Done | New sections 2a (changes after freezing) and 8 (final results) |
| 15 | Miss analysis, interpretation, methods draft, venues | ✅ Done | `results/ANALYSIS.md`, `PAPER_METHODS.md`, `VENUES.md`; code `explain.py` |

## Numbers so far
- 4.6 million variants in 20,114 genes (December 2026)
- Development set: 2,013 genes (BRCA1, BRCA2, TP53 plus a random 10%), 486,680 variants (10.5%); excluded from all results
- No download or parse errors
- Development check (internal only): boosted 21 has C 0.69 and catches 28.5% of changes in the top 5%; same ranking of methods as the 3-gene study
- **Variant-facts rule (decided in advance): not added.** With them C rises 0.69 → 0.80, but the top-5% catch falls 28.5% → 27.2% and lift falls 4.8× → 4.2×. The rule needs both to improve, so the final model keeps 21 features. Worth a sentence in the paper: variant type and consequence help order the bulk of variants but not the top of the list
- **Feature removal (21:41):** without current evidence the catch falls 24.2% → 11.5% (it carries the model); without the label 23.9% (redundant). **Without change history it goes UP to 27.6% (lift 5.0×).** Cause found: our data starts Jan 2023, so "months in ClinVar" and "months since last change" mostly count months since Jan 2023. They track the calendar, not the variant (median 12 at month 12, 36 at month 37), and at test time they take values the model rarely saw in training. **You chose: fix and rerun (21:48).** Fix: every history feature looks back at most K months, so it means the same thing in every month. K is chosen on development genes only (6, 12 or 24 months; rule fixed in code before running). The uncapped results are kept aside as `reports_v1_history_uncapped` for the methods note.
- **History window chosen (21:59, development genes only): 6 months.** Top-5% catch: uncapped 28.5%, 6 months 29.3%, 12 months 29.4%, 24 months 28.4%. 6 and 12 are within 0.5 points, so the rule takes the higher C-index: 6 months (0.708 vs 0.703; uncapped 0.688). Lift 4.8× → 5.3×.
- **Variant-facts rule, redone with the fix (22:04): now ADDED.** With the 6-month window, variant facts raise both measures on development genes: C 0.708 → 0.811, top-5% catch 29.3% → 31.0%, lift 5.3× → 5.4×. So the final model is the 21 features + 14 variant facts (variant type, consequence, number of conditions). Same rule as before; the earlier "not added" came from the flawed history features.
- **Final Table 1, with the fix (22:20, before 95% intervals):** final model (21 + variant facts, 6-month history): **C 0.786, catches 27.5% of 3-month changes in the top 5%, lift 5.0×.** Boosted 35: 0.691 / 23.7% / 4.7×. Logistic (same features): 0.666 / 22.8% / 3.5×. Label-only rate: 0.589 / 15.2% / 1.8×. No skill: 0.500 / 5.0% / 1.0×
- **Feature removal, with the fix (22:42).** Final model: 27.5% / C 0.786. Without current evidence: 24.3% / 0.772 (biggest loss at the top of the list). Without variant facts: 26.5% / 0.686 (biggest loss in overall ordering). Without the current label: 27.8% / 0.785 (no loss, redundant with evidence). Without change history: 27.9% / 0.787 (no loss; no longer harmful, but adds nothing on top of the rest)
- **Unseen genes, with the fix (22:59).** In each of 5 gene groups, a model that never saw those genes does as well as one that did: top-5% catch 30.2 vs 30.5%, 30.1 vs 30.4%, 28.5 vs 28.8%, 28.0 vs 27.0%, 26.1 vs 25.8%; C-index within 0.003 every time. The model works on new genes.
- *Superseded (uncapped history):* **Final Table 1 (before 95% intervals):** boosted 21: C 0.678, catches 24.2% of 3-month changes in the top 5%, lift 4.0×. Logistic 0.669 / 21.6% / 3.4×; label-only rate 0.589 / 15.2% / 1.8×; no skill 0.500 / 5.0% / 1.0×. Boosted 35 is slightly higher: 0.695 / 24.5% / 4.3×

## Decisions log
- **5 Dec:** all-gene study for the paper; app stays a small-panel demo with its finalized table design (3 genes plus a few small genes); app model rework to be decided later.
- **5 Dec:** methodology frozen (see `docs/ALL_GENES.md`, section 2).
- **5 Dec, 21:01:** change-rate spikes are real bulk relabelling by ClinVar or large labs; data kept unchanged. Mention in the paper.

## Problems and fixes
- **21:00 — safety check paused the run after the build (by design).** 5 months had label changes above 5× the usual monthly rate: Feb 2023, Apr 2023, Mar 2024, Mar 2025, Oct 2026. Checked each: none reverses the next month, and 95–99% of the changed variants in four of them come from one lab re-submitting in bulk (Invitae/Labcorp ×3, Blueprint Genetics). Apr 2023 is ~3,700 BRCA2 variants that ClinVar itself relabelled from uncertain to conflicting; the label stayed. So these are real ClinVar label changes, not a parsing error. **You chose to resume with the data unchanged (21:01).**
- Workstation internet too slow for 42 GB → server downloads and shrinks, the Mac pulls ~143 MB per month.
- Library C-index too slow at 4.6M variants → exact fast version, verified identical.
- **Top-5% catch depended on row order when scores tie** (a no-skill model scored 9.7% instead of 5%). Fixed: tied variants at the 5% cut now count pro rata. Checked against random tie-breaking: matches to 0.1 point; the no-skill model now gives exactly 5%. Fixed before the final runs, so no rerun needed.
