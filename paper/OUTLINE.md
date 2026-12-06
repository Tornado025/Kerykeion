# Paper outline (draft 1, 6 December 2026)

**Target:** IEEE conference in India, 6 pages in the IEEE two-column template. First choice is ICCCNT 2027 (deadline expected around May–June 2027). The alternative is INDICON 2027 (deadline expected around August 2027).
**Audience:** computing and engineering reviewers, not geneticists. They should finish reading with three things: a real data problem, a well-engineered system, and a model with clear, measured gains.
**Length budget:** about 3,800 words of body text, 5 figures, 2 tables, and about 20 references.

---

## The story in four sentences

1. Clinical labels for genetic variants change over time, but ClinVar, the main public database, shows only its latest labels. Labs cannot re-check millions of variants, so they need to know which ones to look at first.
2. We rebuilt 48 monthly ClinVar releases into a point-in-time archive. It records every variant's label in every month and every change between months.
3. On top of the archive, a time-to-event model ranks 4.6 million variants in 20,251 genes by how soon their label is likely to change. If a lab reviews the top 5% of that list, it finds 27.5% of the next quarter's changes: 5.5 times random review and 1.8 times the label-only baseline. The model works as well on genes it never saw in training.
4. The archive also shows what a ClinVar label change usually is: most often a new lab disagreeing with an existing call. That gives curators a simple, actionable signal.

## Title options

- *Kerykeion: Forecasting Clinical Variant Reclassification from the Revision History of ClinVar*
- *Which Variant Changes Next? Time-to-Event Prioritisation of ClinVar Re-review at Scale*
- *Learning from a Database's Past: A Point-in-Time Archive and Survival Model for ClinVar Label Changes*

## Contributions (the list at the end of the Introduction)

1. **A point-in-time archive of ClinVar.** It is built from 48 monthly releases (January 2023 to December 2026) and records each variant's state and every label change. It is open source.
2. **A survival model for prioritising re-review.** It uses only information available at the time of prediction, is evaluated on a rolling monthly basis, and covers every gene. No gene identity is used.
3. **A large-scale evaluation.** It reports a 5.5× gain over random review at the top 5%, generalisation to unseen genes, and a review list that stays stable from month to month.
4. **A description of how ClinVar labels change.** It covers what kinds of change happen, what triggers them, and which signals forecast them.

---

## Sections

### Abstract (about 200 words)
Problem, then what we built, then the headline numbers (C-index 0.786 against 0.589; 27.5% of changes in the top 5%; 5.5× random), then generalisation, then one sentence on what label changes mostly are. Leave out caveats and future work.

### I. Introduction (about 0.75 page)
- Genetic testing reports depend on variant labels: pathogenic, uncertain, benign. Those labels are revised as evidence builds up, and a revision can change what a patient is told.
- ClinVar has millions of variants and publishes a new release every month. Each release replaces the last one, so the history disappears unless someone archives it.
- Guidelines ask labs to re-evaluate variants, but re-evaluating everything is impractical. Most re-checks confirm the existing label; in our BRCA1/BRCA2/TP53 archive, about 95% of lab updates kept their answer. The real need is a ranked queue.
- Gap: existing tools predict what a variant *is* (pathogenicity predictors) or what a VUS will *become*. None predicts *when* ClinVar's own label will change.
- We frame the task as time-to-event ranking over a database's revision history. Contributions list goes here.

### II. Related Work (about 0.4 page, three short paragraphs)
- **Variant interpretation and reclassification studies:** ACMG/AMP rules, and reported reclassification rates (slow, linear growth against fast growth of VUS).
- **Predicting reclassification:** RENOVO (direction, not timing); Markov models of ClinVar classification histories (Ruscheinski et al.), which is our label-rate baseline; language models on submission text (complementary, since we use no text).
- **Survival analysis with machine learning:** discrete-time hazard models, gradient-boosted survival models, and the Uno C-index. One sentence on point-in-time (leakage-free) feature stores.

### III. Data and System (about 1 page)
- **A. Source:** two ClinVar tables per month (variant summary and submission summary). 48 releases, GRCh38 only, all integrity checks passed.
- **B. The point-in-time archive:** the schema in one paragraph:
  - variant;
  - submission and submission version;
  - monthly variant state;
  - change events.
  
  Also cover how a release is turned into state rows, and how the archive answers "what did ClinVar say about variant X in month M" exactly. This is the engineering contribution, so describe it briefly and confidently.
- **C. Label groups and the outcome:** five groups (pathogenic/likely pathogenic, uncertain, benign/likely benign, conflicting, other). A change means the variant moves to a different group. Explain why "other" is not used as a starting point.
- **D. Scale:** 4.6M variants, 20,251 genes, and about 0.28% of variants changing per quarter. Each month brings thousands of changes, with bursts caused by bulk re-submissions from labs.
- **Fig. 1 here** (system overview) and **Fig. 2** (monthly changes over time).

### IV. Method (about 0.9 page)
- **A. Features:** features are computed only from releases up to the prediction month. They come in four groups:
  - current label;
  - current evidence: submitters, the split of their calls, review stars;
  - recent change history, over a 6-month window;
  - variant facts: consequence, variant type, number of conditions.
  
  No gene identity is used.
- **B. Model:** a discrete-time survival (landmark) model. It is a gradient-boosted classifier on (variant, month, months ahead) rows; the monthly hazards are chained into a probability of change within 3 months, and variants are ranked by it. Mention negative sampling with reweighting and Platt calibration.
- **C. Leakage-free rolling evaluation:** the model is retrained for each test month, using only outcomes that ended before that month. Test months are January–September 2026.
- **D. Development/test split:** all design choices were made on separate development genes and earlier months, using rules set in advance. The reported results come from genes and months never used for development. State this plainly as good practice; it is a strength.
- **E. Baselines and metrics:**
  - Baselines: a constant (no-skill) score, the label-only rate (equivalent to a Markov model), logistic regression on the same features, and the boosted model without variant facts.
  - Metrics: Uno C-index, 3-month AUC, lift, and share of changes caught in the top 5% (the operational metric).
  - Uncertainty: 95% intervals from a gene-cluster bootstrap.

### V. Results (about 1.75 pages)
- **A. Main comparison** (**Table I**, **Fig. 3** gain curve):
  - the final model is best on every measure;
  - at 5% of variants reviewed it catches 27.5% of changes, against 15.2% for the label baseline and 5% for random review;
  - at 25% reviewed it catches about 73%.
- **B. Generalisation to unseen genes:** in 5 gene folds, a model that never saw a fold's genes is within 1 point of top-5% catch and 0.003 C-index of one that did. So one model covers all of ClinVar. Put this in the text with numbers rather than a figure, to save space.
- **C. What kinds of change happen, and which are caught** (**Fig. 4**):
  - 77% of changes are a variant becoming conflicting, and 71% are triggered by a lab's first submission on that variant;
  - catch rate by kind of change and by number of submitters, where it reaches 67% for variants with 5 or more submitters;
  - the stand-out signal: a conflict between pathogenic and uncertain calls resolves to pathogenic, and the model catches 99% of these.
- **D. What drives the predictions** (**Fig. 5**):
  - current evidence (disagreement among submitters) drives the top of the list, and variant facts drive the overall ordering;
  - the label "uncertain" adds nothing once the disagreement is known, which makes the model interpretable for curators.
- **E. Practical use:**
  - the top-5% list is about 95% the same from month to month, so after a first pass a curator reviews only about 9,000 new entries a month;
  - filtering to a lab's own genes shrinks it further;
  - bulk re-submissions are caught about as well as evidence-driven changes (26.7% against 27.7%).

### VI. Discussion (about 0.5 page)
- **Why it works:** label changes are mostly disagreement building up on variants that are already in dispute. The revision history captures that.
- **Deployment:** the archive and model run as a web application with a ranked review queue (a screenshot only if space allows).
- **Scope and future work** (one paragraph, framed as next steps):
  - **External evidence:** the model uses ClinVar alone. Adding population frequency, functional assays, missense predictors and literature counts targets the rarer changes driven by new evidence, such as uncertain → pathogenic.
  - **Direction of change:** a competing-risks extension would predict the direction of a change, not just that one is coming.
  - **Longer history:** the archive starts in 2023. A longer history and rolling recalibration would sharpen the probabilities.

### VII. Conclusion (about 0.2 page)
Restate the problem, the system and the 5.5× number. Point to the open-source code.

### References (about 20)
ClinVar (Landrum et al.); ACMG/AMP (Richards et al. 2015); Tavtigian et al. 2018; Deignan et al. 2019 (re-evaluation); reclassification rate studies; RENOVO and its 2024 follow-up; Ruscheinski et al. 2023; the language-model prioritisation paper (*Genome Medicine* 2026); arXiv 2611.07054; Uno C-index; discrete-time survival (Singer & Willett, or Tutz & Schmid); landmarking (van Houwelingen); gradient boosting / scikit-learn; SHAP (Lundberg & Lee); Platt scaling.

---

## Figures and tables, chosen for the paper

| # | What | Why it is in the paper | Status |
|---|---|---|---|
| **Fig. 1** | **System overview.** Monthly ClinVar releases → point-in-time archive (states and change events) → features as of month M → survival model → ranked review queue. A small inset shows the rolling train / calibrate / predict timeline. | Shows the engineering contribution and the leakage-free setup in one picture. IEEE reviewers expect this figure. | **New.** It replaces the old study-design figure. |
| **Fig. 2** | **Label changes per month, 2023–2026.** One line, with bulk re-submission spikes annotated. | Shows that the problem is real and ongoing: thousands of changes every month, invisible on the ClinVar website. | **New.** The data is in `monthly_change_rates.json`. |
| **Table I** | **Main results.** Methods by C-index, 3-month AUC, top-5% catch and lift, with 95% intervals. | The headline. | **Exists.** Trim it to fit one column. |
| **Fig. 3** | **Gain curve.** Share of changes caught against share of variants reviewed. | The practical result in one picture. | **Exists.** Restyle it to IEEE single-column size. |
| **Fig. 4** | **Where the model finds changes.** Paired bars for each kind of change (share of all changes, and share caught), plus catch by number of submitters. | It combines "what is a label change" (a new descriptive finding) with where the model is strongest. | **New.** The data is in `explain.json` and `breakdown.json`. |
| **Fig. 5** | **What drives predictions.** Top SHAP features, coloured by group, with a small panel showing the effect of removing each group. | Interpretability: curators and reviewers want to know why. | **Exists in part.** Simplify the current Fig. 4 to one clean panel or two. |
| **Table II** (optional) | Kinds of change: count per month, share, and catch. | Only if Fig. 4 is too dense. | The data exists. |

**Left out of the main text:** the change curves by starting label (the old Fig. 2) and the unseen-gene bar chart (the old Fig. 5, now a sentence in the text). Calibration, bulk-threshold sensitivity, per-gene results and the history-window development choice can go in an online supplement or repository README if a reviewer asks.

---

## Framing rules for writing

- Lead every results paragraph with what the model achieves. Explain each number in terms of curator workload.
- Present design choices made on development data as **rigour**, not as corrections.
- Limitations go in **one** paragraph framed as scope and next steps. Never use a sentence like "the model fails on X". Instead write "changes driven by evidence outside ClinVar, such as X, are the natural target of the next version".
- Write in the voice of the researchers, not the developers. Do not mention scripts, files, JSON, the VM or bugs.
- Check before quoting: the "95% of lab updates keep their answer" figure is from the three-gene archive (2025–26). Either label it as such or recompute it on all genes.

## Open questions for the authors

1. Authors, affiliations and the corresponding author.
2. The project name in the title: keep "Kerykeion" or not?
3. Can we name the repository / app URL in the paper (no double-blind review at these venues)?
