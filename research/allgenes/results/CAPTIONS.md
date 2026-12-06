# Table and figure captions

Draft captions for the conference paper. Each caption is followed by what the figure shows and how to read it. The numbers come from the files in `figures/` and the JSON files in this folder.

---

## Table 1. Forecasting ClinVar label changes across all genes

*Caption.* Performance of each method on 9 monthly test points (January–September 2026), across 20,251 genes with the development genes excluded. The C-index (Uno, 6-month horizon) measures how well each method ranks variants by time to their next label change. AUC and lift are for a change within 3 months; lift is average precision divided by the base rate. The last column is the share of all 3-month changes found among the 5% of variants ranked riskiest. 95% intervals come from 200 bootstrap resamples of genes.

*What it shows.*
- **The final model is best on every measure:** C 0.786 (0.780–0.791), lift 5.0×. Reviewing its top 5% finds 27.5% (26.5–28.7%) of the changes in the next 3 months, about 5.5 times what random review would find.
- **The current label alone** (the rate at which each label changed in the past) reaches 15.2%.
- **Logistic regression on the same features** reaches 22.8%. The gap shows the non-linear model matters.
- **The 35-feature boosted model without variant facts** reaches 23.7%. The gap shows variant facts matter.

---

## Figure 1. Study design

*Caption.* Timeline of the study.
- **Training and prediction:** for each test month, the model is trained on prediction months whose outcomes ended at least 3 months earlier. It is then Platt-calibrated on the 3 months before the test month, and predicts each variant's label change over the next 6 months.
- **Development:** done on a separate gene set (BRCA1, BRCA2, TP53 and a random 10% of genes per size decile), with outcomes up to December 2025 only. It was never used for the reported results.

*What it shows.* No information from the future reaches any prediction, and every method choice was made on genes and months that the results never touch.

---

## Figure 2. How often labels change

*Caption.* Cumulative share of variants whose label group changes within 1–6 months, by starting group (Kaplan–Meier estimate, test months pooled).

*What it shows.*
- **Label changes are rare.** After 6 months, 1.21% of conflicting variants have changed, 0.89% of pathogenic, 0.61% of uncertain and 0.32% of benign.
- **The current label is a weak guide.** It separates the groups by about fourfold, which is why it is only a modest baseline in Table 1.

---

## Figure 3. Changes caught by reviewing the riskiest variants first

*Caption.* Share of 3-month label changes found when variants are reviewed in order of predicted risk, for the first 25% of variants. Mean over 9 test months. The vertical line marks the top 5%. The dashed line is review in random order.

*What it shows.*
- **The practical use.** At 5% of variants reviewed, the final model has found 27.5% of the coming changes, against 15.2% for the current label and 5% for random review.
- **The gap widens deeper into the list.** At 25% reviewed, the final model finds about 73% of changes, against 53–57% for the other two models.

---

## Figure 4. What the model relies on

*Caption.*
- **Left and middle:** change in top-5% catch and C-index when each feature group is removed and the model retrained.
- **Right:** the 12 features with the largest mean absolute SHAP value (log-odds scale), for the last test month on a 60,000-variant sample. Colour shows the feature group.

*What it shows.*
- **Current evidence matters most for the top of the list.** That means how many submitters there are, how their verdicts split, and how many submissions there are. Removing it lowers the top-5% catch from 27.5% to 24.3%.
- **Variant facts matter most for the overall ordering.** Mainly whether the variant is missense, synonymous or intronic. Removing them lowers the C-index from 0.786 to 0.686.
- **The current label and recent history add nothing once the evidence is known.** Removing either leaves both measures unchanged or slightly higher. The model treats uncertain variants as risky because their submitters disagree, not because of the word "uncertain".

---

## Figure 5. The model works on genes it has never seen

*Caption.*
- **Left:** top-5% catch for 5 random gene groups. Each group is scored by a model trained with its genes (blue) and by one trained without them (orange). Test months January, May and September 2026.
- **Right:** C-index within each starting label.

*What it shows.*
- **The model is not gene-specific.** In every group, the model that never saw those genes is within 1 point of the one that did. It can be applied to genes outside its training data.
- **It ranks within every label, not only between labels.** The C-index within a starting label is 0.71–0.78.

---

## Supplementary: bulk and evidence-driven changes (`bulk_split_1000.json`)

*Caption.* Top-5% catch for three kinds of label change.
- **Bulk:** the change came with a submission from a lab that drove 1,000 or more label changes that month, the 99th percentile of lab-months, set before any scores were looked at.
- **Evidence-driven:** the change came with a new or edited submission from any other submitter.
- **No new submission:** ClinVar changed the label without any submission changing.

*What it shows.*
- **About two-thirds of 2026's label changes are bulk re-submissions** by a few large labs.
- **The model catches them about as well as evidence-driven changes:** 26.7% against 27.7%. The current label alone catches only 7.2% of bulk changes. The labs mostly re-review uncertain, disputed variants, and those are the ones the model ranks high. It can't say *when* a lab will re-submit, but it knows *which* variants they are likely to revisit.

## Supplementary: where the model works and where it doesn't (`breakdown.md`)

*What it shows.*
- **Strongest on variants already in dispute.** Conflicting variants: 39% of changes caught. Uncertain variants: 34%. Variants with 5 or more submitters: 67%. Intronic or splice variants: 56%.
- **Weaker on established labels.** Changes to pathogenic and benign labels are caught 11–12% of the time; the top of the list is mostly uncertain and conflicting variants.
- **Weaker on missense variants:** 20.5%. These are 65% of all changes.
- **Weakest on a few genes, for two different reasons** (checked in `ANALYSIS.md`, section 4).
  - RUNX1 (3%): 288 of its 295 changes are on variants that already had expert-panel review, revised by the panel itself. The model has learned that expert-panel variants almost never change.
  - ABL1 and ASXL1 (2–4%): mostly single-submitter variants that a bulk lab disagreed with for the first time. Nothing in ClinVar announces that in advance.
- **Across the 402 genes with at least 50 changes,** the median catch is 29%.

## Supplementary: what kinds of change happen (`explain.json`, `ANALYSIS.md`)

*What it shows.*
- **77% of label changes are a variant becoming conflicting.** A new lab disagrees with the existing call. Definitive reclassifications are 11%.
- **71% of changes are triggered by a lab submitting on the variant for the first time.**
- **Conflicts between pathogenic and uncertain calls that resolve to pathogenic are caught 99% of the time.**
- **The rare clinically weighty changes are the hardest.** Uncertain → pathogenic is caught 14% of the time; pathogenic → uncertain, 3%.
