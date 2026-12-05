# All-gene study: analysis, interpretation and next steps

Written 6 December 2026. This is the "what does it all mean" document.
- `README.md` has the headline numbers.
- `PAPER_METHODS.md` is the methods text.
- `VENUES.md` covers where to submit.
- New numbers here come from `explain.py` (`explain.json`), which reads the saved test scores only: no retraining and no new choices.

Unless stated otherwise:
- numbers are for the final model, pooled over the 9 test months (Jan–Sep 2026), development genes excluded;
- "catch" means the share of a group's 3-month label changes that land in the overall top 5% of the ranking.

---

## 1. The short version

1. **The model works and generalises.**
   - C-index 0.786. Reviewing the top 5% finds 27.5% of next-quarter changes, 5.5× random.
   - It works the same on genes it never saw, so one model covers every gene.
2. **What a "label change" is in ClinVar is not what most people assume.**
   - **77% of label changes are a variant becoming *conflicting*:** a new lab disagrees with the existing call. Definitive reclassifications (uncertain → pathogenic or benign, pathogenic or benign → uncertain, pathogenic ↔ benign) are only **11%**.
   - **71% of changes are triggered by a lab submitting on the variant for the first time.** Two-thirds come from a handful of labs re-submitting in bulk.
   - This is the most quotable finding for the paper. It also explains most of the model's ceiling.
3. **The model is good at "which", not "when".**
   - Its top 5% changes little from month to month (95% overlap).
   - 91% of the changes it catches were already in its top 5% in each of the three months before.
   - It finds the variants that are *due* for change, not the month of the change. That is the right tool for a curation queue.
4. **The misses are mostly unforecastable from ClinVar alone.** They come in two kinds:
   - a first second opinion arriving on a variant with one submitter;
   - an expert panel re-curating its own variants.
   Section 4 gives the evidence.

---

## 2. What kinds of change happen, and which are caught

| Kind of change | Per month | Share | Catch |
|---|---|---|---|
| Becomes conflicting (a new lab disagrees) | 8,064 | 77% | 27% |
| Conflict resolved (conflicting → single label) | 1,161 | 11% | 39% |
| Uncertain → benign | 574 | 5.5% | 31% |
| Uncertain → pathogenic | 360 | 3.5% | 14% |
| Pathogenic → uncertain | 167 | 1.6% | 3% |
| Benign → uncertain | 65 | 0.6% | 9% |
| Pathogenic ↔ benign | 8 | 0.1% | 4% |

How to read this:
- **Becoming conflicting dominates.** Most are uncertain → conflicting (51% of all changes, catch 36%). The rest are benign → conflicting (17%, catch 12%) and pathogenic → conflicting (10%, catch 12%).
  - Established labels are hard to forecast because they are stable until an outside lab disagrees.
  - This is why pathogenic and benign starting labels score 11–12% in `breakdown.md`.
- **One standout: conflicts between pathogenic and uncertain calls resolve to pathogenic, and the model catches 99% of them** (2,814 changes, 313 a month).
  - In 98% of them, the variant had pathogenic and uncertain calls with no benign call at prediction time.
  - That profile is only 15% of conflicting variants, but it resolves often, and almost always in the pathogenic direction.
  - The mirror case (benign vs uncertain, resolving to benign) is caught only 13% of the time, because it is the common profile (84% of conflicting variants) and resolves slowly.
  - **This is a clean, clinically meaningful result:** a VUS dissent against several pathogenic calls is a reliable flag that the variant will soon be called pathogenic.
- **The clinically weightiest changes are the hardest.**
  - Uncertain → pathogenic: 14%.
  - Pathogenic → uncertain (downgrades): 3%.
  - Pathogenic ↔ benign flips: 4%.
  - These are rare, and usually one lab acting on new external evidence: a paper, functional data, population frequency. None of that is in ClinVar's release history.
  - Say this plainly in the paper. It also motivates adding external evidence (Section 6).

## 3. Who triggers changes

| Trigger | Share of changes | Catch |
|---|---|---|
| A lab submitting on the variant for the first time | 71% | 26% |
| An existing submitter revising | 20% | 37% |
| No submission changed (ClinVar recomputation, withdrawals) | 8% | 23% |

| Submitters at prediction time | Share of changes | Catch |
|---|---|---|
| One | 51% | 20% |
| Two or more | 49% | 36% |

What this shows:
- **The hardest cell:** a variant with a single submitter that changes because a new lab arrives. That is 42% of all changes, caught 20% of the time.
  - Nothing in ClinVar says a second lab is about to test the variant.
  - What the model can do, and does, is say which single-submitter variants are the type that attract disagreement: uncertain, missense and so on.
- **The easiest cell:** an existing submitter revising a variant that already has several submitters. Catch 46%.
- **Across the 402 genes with 50+ changes, the share of single-submitter changes is the strongest predictor of a gene's catch** (Spearman −0.42). The other gene traits are nearly irrelevant:
  - bulk share: −0.13;
  - expert-panel share: +0.14;
  - somatic share: −0.06.

**Bulk re-submissions.** Pooled, the catch is 28.5% for bulk, 27.8% for evidence-driven and 23% for no-new-submission changes. (The per-month means in `bulk_split_1000.json` are 26.7% vs 27.7%; this file pools months, which weights the busy months more.) Either way, bulk changes are caught as well as the rest. That argues against "the model only works on lab noise": the labs re-review the same disputed variants the model flags.

## 4. Why the worst genes are bad

| Gene | Changes | Catch | What happens |
|---|---|---|---|
| **RUNX1** | 295 | 3% | **Expert-panel re-curation.** 288 of the 295 changes are on variants that *already* had expert-panel review (3 stars), revised by the panel itself, mostly uncertain → benign. Expert-panel variants almost never change elsewhere (0.01% per quarter), so the model ranks them last. RUNX1 alone is 63% of all changes to 3-star variants in 2026. |
| **ABL1** | 52 | 2% | **First second opinions in bulk.** 90% single-submitter variants, 90% from a new submitter, 73% bulk, 88% into conflicting. 17% somatic or mixed origin. |
| **ASXL1** | 74 | 4% | Same pattern: 69% single-submitter, 84% new submitter, 80% bulk, 85% into conflicting. 18% somatic or mixed origin. |
| VCAN, DSPP, RANBP2, TNC, RIGI, KMT2C | 52–337 | 3–6% | The same bulk "first second opinion" pattern, 64–96% bulk. |

**Verdict on the earlier hypothesis.** "Expert panels explain the weakest genes" is **right for RUNX1 and wrong for ABL1 and ASXL1.**
- RUNX1 is a panel re-curating its own variants: the ClinGen Myeloid Malignancy expert panel. The submitter name was not checked, but 3-star status and revisions by an existing submitter point to it.
- ABL1, ASXL1 and the rest are bulk labs adding a first dissenting call to single-submitter variants.
- Somatic origin is not the explanation: somatic changes are rare (0.2%) and caught 48% of the time.

**The best genes** (MLH1, NPHP4, NBEAL2, VCL, PKP2, MYH6: 60–75%) are the opposite. Their changes are on multi-submitter uncertain variants (only 13–25% single-submitter) moving into conflict. That is the pattern the model reads best.

**Consequence for the paper.** Gene-level performance is explained by *how* a gene's changes happen, not by the gene. This matches the unseen-gene result: the model is not gene-specific, and neither are its failures.

**One easy, defensible improvement (not done; it would be a model change):** a feature for "variant is under expert-panel review in a gene whose panel is actively re-curating". In 2026 that would rescue most RUNX1 misses. It is small in total (1% of changes), so it is not worth reopening the frozen model for this paper. Mention it as future work.

## 5. Practical use: what a curator gets

| Review the top… | Variants per month | Changes found per month | Precision | Share of all changes | vs random |
|---|---|---|---|---|---|
| 0.1% | 3,676 | 140 | 3.8% | 1.3% | 13× |
| 1% | 36,760 | 872 | 2.4% | 8.4% | 8× |
| 5% | 183,801 | 2,905 | 1.6% | 27.9% | 5.6× |

- **Precision is low in absolute terms** because changes are rare (0.28% of variants per quarter). The right framing is enrichment over random review, plus the fact that the list is stable.
- **The list is stable.** About 95% of the top 5% is the same from one month to the next, so after a first pass a curator only needs to look at about 9,000 new entries a month. A lab or expert panel would filter to its own genes and get a far smaller list.
- **Calibration.** The probabilities are useful for ranking but understate risk at the top.
  - The top decile was predicted at 0.81% and observed at 1.28%.
  - 2026 had more changes than the calibration months (bulk activity grew).
  - Middle deciles share tied scores.
  - Report this honestly in the supplement. A rolling recalibration would fix the level without changing the ranking.

## 6. What could make it into the paper

Main text, in order of strength:
1. **Table 1 and the gain curve (Fig. 3):** a time-aware model beats the label-only baseline by a wide margin. Catch 27.5% vs 15.2%, C-index 0.786 vs 0.589.
2. **Generalisation to unseen genes (Fig. 5):** within 1 point in every fold. One model for all of ClinVar.
3. **What drives it (Fig. 4):**
   - current evidence drives the top of the list;
   - variant facts drive the overall ordering;
   - the word "uncertain" adds nothing once the submitters' disagreement is known.
4. **What a ClinVar label change actually is:** 77% become-conflicting, 71% first submissions, two-thirds bulk. This is a descriptive finding useful well beyond this model. It should be one short paragraph plus one small table (Section 2).
5. **The P-vs-VUS conflict signal:** 99% caught, resolving to pathogenic. A concrete, actionable rule curators can understand.

Supplement:
- bulk vs evidence-driven changes;
- subgroup breakdown;
- the miss analysis (Sections 3 and 4);
- workload table and calibration (Section 5);
- the history-window correction and superseded results.

Limitations to state:
- ClinVar only, with no external evidence (literature, functional assays, population frequency).
- The archive starts in January 2023: left truncation, handled with the 6-month window.
- One test year, with one large bulk event in October 2026.
- "Change" means a change of group, so within-group moves (likely pathogenic ↔ pathogenic) are ignored.
- It predicts which variants will change, not the new label.

## 7. Next steps

**For the paper** (no new modelling):
1. Write the results and discussion from this file and `CAPTIONS.md`. The methods text is in `PAPER_METHODS.md`.
2. Add the "kinds of change" table (Section 2) as a small Table 2. It needs no new figure.
3. Pick the venue. Suggestion in `VENUES.md`: an ACM BCB short paper or AMIA paper about March 2027, then an ASHG abstract in June.
4. Re-check related work just before submission, especially arXiv 2611.07054 (Nov 2026).

**Follow-up research.** Each is a separate piece of work, to be decided before starting:
- **Predict the direction, not just the event.** A competing-risks version that splits into-conflict from resolution and from up- or downgrades. Section 2 shows these behave very differently, and the clinically important ones are rare.
- **External evidence for the hard cases.** Add a gnomAD frequency, a missense predictor (e.g. AlphaMissense or REVEL) and a literature-count feature. These target the 14% uncertain → pathogenic catch and the 3% downgrade catch.
- **Expert-panel activity feature** (Section 4). Small, cheap, and it fixes RUNX1-type misses.
- **Rolling recalibration** for honest probabilities in years with heavy bulk activity.
- **Robustness check never run:** sampling rate 2.5% instead of 0.5%. Expected to change nothing, but reviewers may ask. About 1 hour.

**For the app** (separate, your call): add a few small genes and retrain the app model with the final feature set (21 features + variant facts, 6-month history).
