# Which Variant Changes Next? Forecasting Reclassification in ClinVar from Its Own Revision History

*Author names and affiliations to be added*

---

**Abstract.** Clinical genetic testing relies on shared interpretations of DNA variants, and those interpretations are revised as new evidence appears. ClinVar, the largest public archive of such interpretations, publishes a fresh release every month, and each release replaces the one before it. Earlier labels are not kept in any form that can be queried, and labs have no practical way to tell which of millions of variants are about to change. We rebuilt 48 consecutive monthly releases (January 2023 to December 2026) into a point-in-time archive covering 4.6 million variants in 20,251 genes, and used it to train a discrete-time survival model that ranks variants by how soon their classification is likely to change. The model uses only what ClinVar showed at the time of prediction, and it was evaluated month by month on data never used to design it. It reached a concordance index of 0.786, against 0.589 for a baseline that uses the current label alone. Reviewing the top 5% of its ranking would surface 28.5% of all changes in the following three months, 5.7 times what random review finds. Performance held on genes the model had never seen. The archive also shows that most label changes are not reversals but new disagreement: 78% are a variant becoming "conflicting" after a further lab submits its own call.

**Keywords:** ClinVar, variant reclassification, survival analysis, temporal databases, gradient boosting, clinical genomics

---

## I. Introduction

Clinical genetic testing depends on the interpretation of individual DNA variants. When a laboratory finds a variant in a gene such as *BRCA2*, it assigns one of five classifications, from benign to pathogenic, following the ACMG/AMP guidelines [2]. Many laboratories deposit these classifications in ClinVar [1]. ClinVar aggregates them into a single summary for each variant and now covers several million variants from thousands of submitters. Laboratories, clinicians and annotation pipelines all rely on this summary as a shared reference.

The classifications change over time. New case data, large functional assays [16] and better population frequencies can move a variant of uncertain significance to benign or pathogenic, and a second laboratory may reach a conclusion different from the first. A reclassification can change the clinical management of a patient and of their relatives, so professional guidance recommends that earlier results be re-evaluated [4]. The same guidance acknowledges that routine re-evaluation of every variant is impractical. Most of that effort also confirms what is already known: in our archive of *BRCA1*, *BRCA2* and *TP53*, about 95% of laboratory updates between January 2025 and November 2026 left the classification unchanged.

What is needed is a prioritised review queue, ordered by how soon each variant's classification is likely to change. Building one requires knowing how classifications have changed in the past. ClinVar publishes a complete new release every month, and its public interface shows only the latest state, so this history is not available in any directly usable form.

In this paper we reconstruct that history and learn from it. We treat ClinVar's monthly releases as successive versions of a database, rebuild them into a point-in-time archive, and frame the question "which variant will change next?" as a time-to-event ranking problem over the archive. This differs from existing work. Pathogenicity predictors estimate what a variant is, and reclassification models such as RENOVO [6] estimate what an uncertain variant will become. To our knowledge, no published method uses ClinVar's own release history to estimate *when* a classification will change.

Across 20,251 genes, the resulting model places 28.5% of the next quarter's classification changes within the top 5% of its ranking. That is 5.7 times the yield of random review, and it is unchanged on genes the model has never seen. The main contributions of this work are:

1. a point-in-time archive of 48 monthly ClinVar releases that records the state of every variant in every month and every change between months;
2. a discrete-time survival model for prioritising re-review, trained and evaluated under a leakage-free rolling protocol and independent of gene identity;
3. an evaluation across all of ClinVar showing large gains over label-based baselines, generalisation to unseen genes, and a ranking that is stable from month to month;
4. a characterisation of how ClinVar classifications change in practice, and which signals precede those changes.

The rest of the paper is organised as follows. Section II reviews related work. Section III describes the data and the archive, and Section IV the model and evaluation protocol. Section V presents the results, and Section VI discusses their implications and the directions they open.

## II. Related Work

**Variant interpretation and reclassification.** The ACMG/AMP framework [2] combines evidence of fixed strengths into a classification. Tavtigian et al. [3] showed that this framework behaves like a Bayesian calculation. Expert panels coordinated by ClinGen [18] review selected genes and override individual lab submissions. Studies of reclassification report that a meaningful fraction of uncertain variants are eventually resolved, most often to benign [5], and that labs can settle many conflicting interpretations once they compare evidence [17]. These studies measure how often reclassification happens after the fact. We aim to anticipate it.

**Predicting reclassification.** RENOVO [6] trains a classifier to predict the eventual pathogenic or benign outcome of uncertain variants, and a later study checked its predictions against subsequent reclassifications [7]. Ruscheinski et al. [8] modelled ClinVar classification histories as Markov chains. The change rate of the current label used as our main baseline is equivalent to that approach. More recently, language models applied to submission text have been used to rank uncertain variants for review [9]. That work is complementary to ours, since we use no free text. Neither line of work models the time until the next change across all of ClinVar.

**Survival analysis with machine learning.** Discrete-time hazard models turn time-to-event prediction into a sequence of binary problems, so any probabilistic classifier can be used [11]. Landmarking [12] refits the model at successive prediction times using only information available at each one, which suits a database that is released monthly. Gradient-boosted trees [13], [21] are a strong default for tabular data of this kind. Neural survival models [19] exist, but they offer little here given the size and structure of the features. We evaluate ranking quality with Uno's censoring-adjusted concordance index [10], and we explain predictions with SHAP values [14].

## III. Data and System

### A. Data Source

ClinVar is distributed as monthly releases on the NCBI FTP server. From each of the 48 releases between January 2023 and December 2026, we used two tables:

- the variant summary, with one row per variant, carrying its aggregate classification and review status;
- the submission summary, with one row per submitted interpretation (SCV record), carrying the submitter, its classification and the date of its last evaluation.

We restricted the data to GRCh38 coordinates, removed free-text fields, and reduced HGVS expressions to a coarse molecular consequence. This brought each release to about 140 MB without losing any variant or submission record. All 48 releases were parsed without error. The December 2026 release alone contains 4.64 million variants and 6.90 million submissions.

### B. Point-in-Time Archive

The archive models each release as a version of the database. Its relational schema separates the stable entities from their state over time:

- the stable entities are variants, genes, submitters and releases;
- each submitted interpretation is stored once, with a new version recorded only when the submitter changes it;
- a state table records, for every variant and release, the aggregate classification, the review status, the number of submitters and the distribution of their calls;
- a change-event table records every transition between classification groups, with the release in which it occurred and the submissions that changed with it.

With this design, the question "what did ClinVar report for this variant in this month?" has an exact answer. Every model feature is a function of rows dated at or before the prediction month. The same schema, implemented in PostgreSQL, backs a web application that displays each variant's history and the current review queue. For modelling at full scale, the state table is also kept in columnar form, as a variant-by-release matrix together with per-release snapshots. Fig. 1 gives an overview.

### C. Classification Groups and Change Events

We map ClinVar's aggregate classifications to five groups:

- pathogenic or likely pathogenic (P);
- uncertain significance (V);
- benign or likely benign (B);
- conflicting classifications (C);
- all remaining categories, such as drug response or risk factor (O).

A change event is a transition between groups in consecutive releases. Movement within a group, such as from likely pathogenic to pathogenic, is not counted. Variants in group O are not used as starting points, since leaving O usually marks a first substantive assessment rather than a reclassification. A transition into O is still counted as a change.

### D. Dataset Characteristics

At each prediction month, the cohort contains every germline variant on GRCh38 that maps to a single gene and belongs to group P, V, B or C. In the 2026 test period this was about 4.1 million variants per month. For any single variant a change is rare: 0.28% of the cohort changes group within a three-month window. Across the whole cohort, though, that is more than 11,000 changes per quarter. Activity is also uneven over time (Fig. 2). A typical release changes the group of about 1,800 variants, but bulk re-submissions by large laboratories produce sharp peaks; the largest, in February 2023, changed about 42,000 variants in a single release.

## IV. Methods

### A. Problem Formulation

Let $g_i(t)$ be the classification group of variant $i$ in release $t$. At a prediction month $c$, the risk set contains every variant with $g_i(c) \in \{P, V, B, C\}$, and the event time of variant $i$ is

$$T_i = \min\{k \geq 1 : g_i(c+k) \neq g_i(c)\},$$

the number of months until its group first changes. Observation is censored after six months, at the last available release, or when the variant is withdrawn from ClinVar. The task is to rank the risk set by $\Pr(T_i \leq 3)$, the probability of a change within the next quarter, using only releases up to and including $c$.

### B. Features

Each variant is described by 35 features computed from the archive at month $c$ (Table I). The label features encode the current group. The evidence features summarise the submissions behind the current classification: the review status, the numbers of submitters and submissions, and the count and share of pathogenic, uncertain and benign calls. The history features count past changes and the months since the last one. They look back at most six months, because the archive begins in January 2023, and longer windows would mostly encode calendar time. The variant features record the molecular consequence, the variant type and the number of associated conditions. Gene identity is deliberately left out, so that the model can score genes that were absent from its training data.

**Table I.** Feature groups.

| Group | No. | Description |
|---|---|---|
| Label | 5 | Current classification group (one-hot) |
| Evidence | 12 | Review stars; submitters; submissions; count and share of pathogenic, uncertain and benign calls |
| History | 4 | Past changes, months since last change, months observed, change rate (6-month window) |
| Variant | 14 | Molecular consequence, variant type, number of conditions |

### C. Discrete-Time Hazard Model

Following the landmark approach [12], we model the monthly hazard

$$h_k(\mathbf{x}) = \Pr(T = k \mid T \geq k, \mathbf{x}), \qquad k = 1, \ldots, 6.$$

Every variant at risk at $c$ contributes one training row for each month in which it remained under observation. A row is labelled 1 if the change occurred in that month. A single gradient-boosted classifier [13], [20] receives $\mathbf{x}$ together with $k$, so one model covers all horizons. The probability of a change within $K$ months is

$$F_K(\mathbf{x}) = 1 - \prod_{k=1}^{K} \bigl(1 - h_k(\mathbf{x})\bigr),$$

and variants are ranked by $F_3$.

Only about one row in a thousand is an event. We therefore keep every event row and subsample the remaining rows at 0.5%, giving each sampled row a weight of 200 so that the estimated hazard remains unbiased. The hyperparameters were fixed in advance: 100 boosting iterations, at most 7 leaves per tree, at least 150 samples per leaf, an L2 penalty of 30 and a learning rate of 0.05. The output is recalibrated with Platt scaling [15] on the three most recent months.

### D. Evaluation Protocol

The model is evaluated with a rolling origin. For each test month $c$, it is trained on prediction months up to $c-4$, whose outcomes are complete by $c-3$. It is then calibrated on months $c-3$ to $c-1$ and used to score the full risk set at $c$. This is repeated for the nine test months from January to September 2026, with outcomes followed to December 2026. At no point does the model see information from after $c$, which matches how it would be run in deployment.

Two design decisions were made before evaluation: the length of the history window, and whether to include the variant features. Both were settled on 2025 data from a random 10% of genes, and a change was accepted only if it improved both the C-index and the recall at 5%. Because every test month falls in 2026, the evaluation covers all 20,251 genes without overlapping the data used for these choices.

We compare the model with four baselines:

- a constant score;
- the historical change rate of the current group, which is equivalent to a first-order Markov model over groups [8];
- logistic regression on the same features;
- the boosted model without the variant features.

We report four metrics:

- Uno's C-index [10] at six months;
- the AUC for a change within three months;
- lift, defined as the three-month average precision divided by the event rate;
- recall at 5%, the fraction of all three-month changes that fall among the 5% of variants ranked highest.

Recall at 5% corresponds most directly to how a curation team would use the ranking. Each metric is averaged over the nine test months. 95% confidence intervals are obtained by a cluster bootstrap over genes (200 replicates).

## V. Results

### A. Overall Performance

Table II compares the five methods. The proposed model scores highest on every metric, with a C-index of 0.786 (95% CI 0.781–0.789) and a recall at 5% of 28.5% (27.5–29.8%). The current-group baseline reaches a C-index of 0.589 and a recall at 5% of 15.2%; it captures the known differences in stability between groups but nothing about individual variants. Logistic regression on the same features reaches 0.664, which indicates that interactions among the features, captured by the trees, account for much of the gain. Without the variant features, the boosted model falls to 0.691.

**Table II.** Ranking performance on nine test months (January–September 2026), with 95% confidence intervals.

| Method | C-index | AUC | Lift | Recall@5% |
|---|---|---|---|---|
| Constant | 0.500 | 0.500 | 1.0 | 5.0 |
| Current group | 0.589 (0.582–0.595) | 0.608 | 1.7 | 15.2 (14.1–16.3) |
| Logistic regression | 0.664 (0.654–0.673) | 0.671 | 3.4 | 23.1 (22.2–24.1) |
| Boosted, no variant features | 0.691 (0.684–0.698) | 0.701 | 5.1 | 24.2 (23.1–25.3) |
| **Proposed** | **0.786 (0.781–0.789)** | **0.790** | **5.2** | **28.5 (27.5–29.8)** |

Fig. 3 plots recall against the fraction of variants reviewed. The proposed model leads at every depth of review. At 5% it recovers 28.5% of the changes that occur within three months, a 5.7-fold enrichment over random review and 1.9 times the current-group baseline. At 25% it recovers 73.2%, against 53–56% for the other learned models. Precision at 5% is 1.6%, against an event rate of 0.28%.

### B. Generalisation to Unseen Genes

To test whether the model depends on gene-specific patterns, we split the genes into five random folds. For each fold, we trained one model that included the fold's genes and one that excluded them, and scored both on that fold. In every fold, the two models were within one percentage point of each other in recall at 5% and within 0.002 in C-index. The model can therefore score any gene in ClinVar, including genes with little history of change, without gene-specific retraining.

### C. Performance by Type of Change

The archive also shows what kinds of change occur. Over the test period:

- 77.6% of changes moved a variant into the conflicting group;
- 11.2% resolved an existing conflict;
- 10.9% were transitions between uncertain and definitive groups;
- 71.8% coincided with a laboratory submitting on the variant for the first time.

Reclassification in ClinVar is therefore driven mainly by accumulating disagreement, not by variants being resolved.

Fig. 4 breaks recall down along these lines. Recall rises with the number of existing submitters: 19.1% for variants with a single submitter, 30.9% for two to four, and 68.2% for five or more. It is 43.9% for variants that are already conflicting and 59.1% for intronic and splice variants. The most predictable transitions are conflicts that resolve to pathogenic: the model placed 99.0% of these changes (3,205 in total) in its top 5% before they occurred. Recall is lower for transitions out of established groups, such as pathogenic to uncertain. These transitions make up 2.3% of changes and usually follow evidence published outside ClinVar (Section VI).

### D. Feature Importance

Fig. 5 combines feature-group ablation with SHAP values [14]. The evidence features carry most of the signal at the top of the ranking: without them, recall at 5% falls from 28.5% to 24.6%. The variant features matter most for the ordering as a whole: without them, the C-index falls from 0.786 to 0.684. Removing the label or history features changes neither metric by more than 0.2 points. The model therefore treats an uncertain variant as likely to change because its submitters disagree, not because of the label itself. As a result, each prediction can be traced back to the submissions that support it.

### E. Ranking Stability and Review Workload

A review queue is only practical if it is stable from month to month. On average, 95.1% of the top 5% carried over to the following month. Of the changes the model recovered, 92.2% had been in its top 5% in each of the three preceding months. A team monitoring all of ClinVar would therefore face about 10,000 new entries per month after the initial review, and a laboratory restricting the queue to its own genes would see a small fraction of that. Performance was also consistent across sources of change. Bulk re-submissions by a few large laboratories accounted for 66.7% of changes in 2026, and recall on them (28.5%) matched recall on all other submitter-driven changes (28.4%).

## VI. Discussion

The results suggest why a database's own revision history is predictive. Most classification changes in ClinVar are the result of accumulating disagreement, and that disagreement becomes visible before the summary changes. Submissions pile up, the calls begin to split, and the variant tends to be of a type that laboratories find difficult to classify. The survival model reads these signals month by month and turns them into a ranking that is accurate, stable and explainable. Because it uses no gene identity, the same model serves every gene, including genes added to ClinVar after training.

In practice, the ranking can sit alongside a laboratory's existing re-evaluation process. A laboratory or expert panel would filter the queue to its own genes, review the variants at the top, and revisit only the small number of new entries each month. Each flag comes with the submissions behind it, so a curator can see at once why a variant was ranked highly. The web application built on the archive supports exactly this workflow.

The archive is also useful beyond prediction. It records exactly what ClinVar reported on any past date, which supports audit, the reproduction of earlier reports, and decisions about re-contacting patients. The descriptive results in Section V-C are a contribution in their own right. Reclassification is usually pictured as uncertain variants being resolved, but most of what changes in ClinVar each month is new disagreement among submitters. That distinction matters for anyone who tracks or models variant interpretation.

**Limitations and future work.** The model draws only on ClinVar's release history. Its lowest recall is on moves out of established classifications and from uncertain to pathogenic, which typically follow evidence from outside ClinVar, such as a new publication, a functional assay or an update to population frequencies. Adding these sources (population frequencies, functional scores, missense predictors and literature counts) is the most direct way to extend the work, and the archive already provides the time-aligned framework needed to add them without leakage. Several other extensions follow naturally:

- a competing-risks formulation that predicts the direction of a change, not only its timing;
- tracking movement within classification groups;
- evaluation over additional years as the archive grows;
- periodic recalibration, so that the predicted probabilities can be read as absolute risks as well as used for ranking.

## VII. Conclusion

ClinVar's monthly releases record how the interpretation of clinical variants changes, but each new release replaces the one before it. We rebuilt 48 releases into a point-in-time archive and used it to train a discrete-time survival model that ranks 4.6 million variants by how soon their classification is likely to change. Reviewing the top 5% of this ranking recovers 28.5% of the following quarter's changes, 5.7 times the yield of random review, and the model performs equally well on genes it has never seen. The archive and model give laboratories a practical way to direct limited review effort to the variants most likely to need it. The code is publicly available.

---

## References

*(IEEE style. Entries marked [verify] need their full bibliographic details checked before submission.)*

[1] M. J. Landrum *et al.*, "ClinVar: improvements to accessing data," *Nucleic Acids Res.*, vol. 48, no. D1, pp. D835–D844, 2020.
[2] S. Richards *et al.*, "Standards and guidelines for the interpretation of sequence variants: a joint consensus recommendation of the ACMG and AMP," *Genet. Med.*, vol. 17, no. 5, pp. 405–424, 2015.
[3] S. V. Tavtigian *et al.*, "Modeling the ACMG/AMP variant classification guidelines as a Bayesian classification framework," *Genet. Med.*, vol. 20, no. 9, pp. 1054–1060, 2018.
[4] J. L. Deignan *et al.*, "Points to consider in the reevaluation and reanalysis of genomic test results: a statement of the ACMG," *Genet. Med.*, vol. 21, no. 6, pp. 1267–1270, 2019.
[5] J. Mersch *et al.*, "Prevalence of variant reclassification following hereditary cancer genetic testing," *JAMA*, vol. 320, no. 12, pp. 1266–1274, 2018.
[6] V. Favalli *et al.*, "Machine learning-based reclassification of germline variants of unknown significance: the RENOVO algorithm," *Am. J. Hum. Genet.*, vol. 108, no. 4, pp. 682–695, 2021.
[7] [verify] RENOVO follow-up study, *J. Transl. Med.*, 2024 (doi:10.1186/s12967-024-05508-w).
[8] [verify] Ruscheinski *et al.*, reclassification dynamics of ClinVar variants, *bioRxiv*, 2023 (doi:10.1101/2023.01.24.525342).
[9] [verify] Language models for prioritising variants for review, *Genome Med.*, 2026 (doi:10.1186/s13073-026-01661-7).
[10] H. Uno *et al.*, "On the C-statistics for evaluating overall adequacy of risk prediction procedures with censored survival data," *Stat. Med.*, vol. 30, no. 10, pp. 1105–1117, 2011.
[11] G. Tutz and M. Schmid, *Modeling Discrete Time-to-Event Data*. Cham, Switzerland: Springer, 2016.
[12] H. C. van Houwelingen, "Dynamic prediction by landmarking in event history analysis," *Scand. J. Stat.*, vol. 34, no. 1, pp. 70–85, 2007.
[13] J. H. Friedman, "Greedy function approximation: a gradient boosting machine," *Ann. Stat.*, vol. 29, no. 5, pp. 1189–1232, 2001.
[14] S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Proc. NeurIPS*, 2017, pp. 4765–4774.
[15] J. Platt, "Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods," in *Advances in Large Margin Classifiers*. Cambridge, MA, USA: MIT Press, 1999, pp. 61–74.
[16] G. M. Findlay *et al.*, "Accurate classification of BRCA1 variants with saturation genome editing," *Nature*, vol. 562, pp. 217–222, 2018.
[17] S. M. Harrison *et al.*, "Clinical laboratories collaborate to resolve differences in variant interpretations submitted to ClinVar," *Genet. Med.*, vol. 19, no. 10, pp. 1096–1104, 2017.
[18] H. L. Rehm *et al.*, "ClinGen — the Clinical Genome Resource," *N. Engl. J. Med.*, vol. 372, no. 23, pp. 2235–2242, 2015.
[19] H. Kvamme, Ø. Borgan, and I. Scheel, "Time-to-event prediction with neural networks and Cox regression," *J. Mach. Learn. Res.*, vol. 20, no. 129, pp. 1–30, 2019.
[20] F. Pedregosa *et al.*, "Scikit-learn: machine learning in Python," *J. Mach. Learn. Res.*, vol. 12, pp. 2825–2830, 2011.
[21] T. Chen and C. Guestrin, "XGBoost: a scalable tree boosting system," in *Proc. ACM SIGKDD*, 2016, pp. 785–794.

---

## Figure captions

**Fig. 1.** System overview. Monthly ClinVar releases are reduced and loaded into a point-in-time archive of variant states, versioned submissions and change events. Features are computed as of each prediction month and passed to a discrete-time survival model, which produces a ranked review queue. Bottom: the rolling schedule used for each test month *c*.

**Fig. 2.** Number of variants changing classification group in each monthly ClinVar release, January 2023 to December 2026 (log scale). Orange bars mark large bulk re-submissions by single laboratories and, in April 2023, a large relabelling by ClinVar. The shaded region is the test period.

**Fig. 3.** Recall as a function of the fraction of variants reviewed, in order of predicted risk, averaged over the nine test months. Recall is the share of all classification changes within three months that are found. The marked point is the proposed model at 5%.

**Fig. 4.** Recall at 5% by subgroup. (a) By type of change, with each type's share of all changes shown for reference. (b) By number of submitters at prediction time; the dashed line marks random review (5%).

**Fig. 5.** What drives the ranking. (a), (b) Change in recall at 5% and in C-index when each feature group is removed and the model retrained. (c) The ten features with the largest mean absolute SHAP value, coloured by group.
