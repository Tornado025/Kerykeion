# Which Variant Changes Next? Forecasting Reclassification in ClinVar from Its Own Revision History

Ranjith RD, Rishon Thomas Joby, Pratiba D (corresponding author)  
Department of Computer Science and Engineering, RV College of Engineering, Bengaluru 560059, India

---

**Abstract.** ClinVar aggregates clinical interpretations of DNA variants from thousands of laboratories and publishes a new release every month. Each release overwrites the previous one, so the history of a variant's classification cannot be queried directly, and laboratories have no systematic way to decide which variants to re-review. This paper rebuilds 48 monthly releases, from January 2023 to December 2026, into a point-in-time archive of 4.6 million variants in 20,251 genes. A discrete-time survival model trained on the archive ranks variants by the probability that their classification changes within three months. Over nine test months in 2026, the model reached a concordance index of 0.786, compared with 0.589 for a baseline based on the current classification. The top 5% of its ranking contained 28.5% of the changes that followed, and accuracy on genes held out of training matched accuracy on genes included in it. Most changes, 77.6%, were variants becoming conflicting after another laboratory submitted a different classification.

**Keywords:** ClinVar, variant reclassification, survival analysis, temporal databases, gradient boosting, clinical genomics

---

## I. Introduction

Clinical genetic testing depends on how individual DNA variants are interpreted. A laboratory that finds a variant in a gene such as *BRCA2* classifies it on a five-tier scale from benign to pathogenic under the ACMG/AMP guidelines [2], and many laboratories deposit these classifications in ClinVar [1]. ClinVar combines the submissions for each variant into one summary classification. It now holds several million variants from thousands of submitters and is a standard reference for laboratories, clinicians and annotation pipelines.

These classifications change. New case data, functional assays [16] and population frequency data can move a variant of uncertain significance to benign or pathogenic, and a second laboratory may disagree with the first. Because a reclassification can alter the care of a patient and their relatives, the ACMG recommends re-evaluating earlier results, while noting that routine re-evaluation of every reported variant is not feasible [4]. Most re-evaluation also leaves the result as it was: about 95% of laboratory updates to *BRCA1*, *BRCA2* and *TP53* variants between January 2025 and November 2026 kept the same classification.

A queue ordered by how soon each classification is likely to change would direct this effort to where it is needed. Such a queue has to be learned from past changes, but ClinVar's public interface shows only the latest release, and older releases are distributed as separate snapshots with no link between them. Web crawlers have long solved a similar problem, deciding which pages to refetch from each page's history of changes [22], [23].

This paper treats the monthly releases as versions of one database. The releases are rebuilt into a point-in-time archive, and the question of which variant will change next is posed as a time-to-event ranking problem over that archive. Pathogenicity predictors estimate what a variant is, and reclassification models such as RENOVO [6] estimate what an uncertain variant will become. To our knowledge, no published method uses ClinVar's release history to estimate *when* a classification will change.

The contributions are:

1. a point-in-time archive of 48 monthly ClinVar releases that records the state of every variant in every month and every change between months;
2. a discrete-time survival model that ranks variants for re-review without using gene identity, evaluated month by month over all 20,251 genes;
3. an analysis of the kinds of change that occur in ClinVar and of the archive features that precede them.

Section II reviews related work. Section III describes the data and the archive, Section IV the model and evaluation protocol, Section V the results, and Section VI their implications and limitations.

## II. Related Work

**Variant reclassification.** Most work on reclassification measures it after the fact. Mersch et al. [5] reported reclassification rates in a large hereditary cancer testing cohort and found that most resolved variants of uncertain significance moved to benign. Harrison et al. [17] showed that laboratories settle many conflicting interpretations once they compare evidence, and ClinGen expert panels [18] now review selected genes and override individual submissions. The ACMG statement on re-evaluation [4] asks laboratories to revisit earlier results but gives no method for choosing which ones.

**Predicting variant outcomes.** RENOVO [6] is a random forest trained on variants whose classification was later resolved, and Bonetti et al. [7] checked its calls against reclassifications that happened afterwards. Li et al. [9] applied language models to submission text to rank variants for clinical review. Ruscheinski et al. [8] described ClinVar classification histories as Markov chains, which is close to the current-group baseline we use in Section V. These methods predict which class a variant belongs in. How soon its public classification will move has not been modelled.

**Forecasting when records change.** The closest precedent comes from web crawling. A crawler cannot refetch every page, so it has to predict which pages have changed. Cho and Garcia-Molina [22] estimated each page's rate of change from its fetch history and used the estimates to schedule refreshes. Olston and Pandey [23] scheduled recrawls by how long a page's content tends to persist, and Radinsky and Bennett [24] improved change prediction by adding the page's content and related pages to its history. Re-review in ClinVar has the same structure, with a curator in place of the crawler.

We model the time to change with discrete-time survival analysis [11]. Each variant contributes one row per month at risk, and a binary classifier estimates the monthly hazard. Suresh et al. [25] compared this formulation, fitted with several machine-learning classifiers, against Cox regression and found it competitive or better. Landmarking [12] refits the model at each prediction time on the information available then, and we use it to match ClinVar's monthly releases.

## III. Data and System

### A. Data Source

ClinVar releases are published monthly on the NCBI FTP server. Two tables were taken from each of the 48 releases between January 2023 and December 2026. The variant summary has one row per variant with its aggregate classification and review status. The submission summary has one row per submitted interpretation, known as an SCV record, with the submitter, the classification and the date it was last evaluated. Records were restricted to GRCh38 coordinates, free-text fields were dropped, and HGVS expressions were reduced to a coarse molecular consequence. Each release then occupies about 140 MB with every variant and submission record retained. The December 2026 release contains 4.64 million variants and 6.90 million submissions.

### B. Point-in-Time Archive

The archive stores each release as a version of the database. Variants, genes, submitters and releases are stable entities. A submitted interpretation is stored once and gains a new version only when its submitter changes it. A state table holds, for every variant and release, the aggregate classification, the review status, the number of submitters and the distribution of their calls. A change-event table records every transition between classification groups, the release in which it happened and the submissions that changed with it.

The archive can therefore return exactly what ClinVar reported for any variant in any month, and every model feature is computed from rows dated at or before the prediction month. The schema is implemented in PostgreSQL and serves a web application that shows each variant's history and the current review queue. For modelling, the state table is also stored as a columnar variant-by-release matrix. Fig. 1 shows the full pipeline.

### C. Classification Groups and Change Events

Aggregate classifications are mapped to five groups, written P for pathogenic or likely pathogenic, V for uncertain significance, B for benign or likely benign, C for conflicting classifications and O for all other categories, such as drug response or risk factor. A change event is a move between groups in consecutive releases. A move within a group, such as from likely pathogenic to pathogenic, is not counted. Variants in O are not used as starting points, because leaving O usually marks a first substantive assessment rather than a reclassification, but a move into O counts as a change.

### D. Dataset Characteristics

At each prediction month the cohort holds every germline GRCh38 variant that maps to a single gene and is in group P, V, B or C, about 4.1 million variants per month in 2026. For any one variant a change is rare: 0.28% of the cohort changes group within three months. Across the cohort this is more than 11,000 changes per quarter.

Fig. 2 shows the number of changes in each release. The median release changes about 1,800 variants. Bulk re-submissions by large laboratories produce sharp peaks, the largest being about 42,000 changes in February 2023, and they account for 66.7% of changes in 2026.

## IV. Methods

### A. Problem Formulation

Let $g_i(t)$ be the classification group of variant $i$ in release $t$. At a prediction month $c$, the risk set contains every variant with $g_i(c) \in \{P, V, B, C\}$, and the event time of variant $i$ is

$$T_i = \min\{k \geq 1 : g_i(c+k) \neq g_i(c)\},$$

the number of months until its group first changes. Observation is censored after six months, at the last available release, or when the variant is withdrawn from ClinVar. The task is to rank the risk set by $\Pr(T_i \leq 3)$, the probability of a change within three months, using only releases up to and including $c$.

### B. Features

Each variant is described by 35 features computed at month $c$, grouped as in Table I. The label features encode the current group. The evidence features summarise the submissions behind the current classification: review status, the numbers of submitters and submissions, and the count and share of pathogenic, uncertain and benign calls. The history features count past changes and the months since the last one. They look back six months, because the archive begins in January 2023 and longer windows would mostly encode calendar time. The variant features record molecular consequence, variant type and the number of associated conditions. Gene identity is not a feature, so the model can score genes that were absent from training.

**Table I.** Feature groups.

| Group | No. | Description |
|---|---|---|
| Label | 5 | Current classification group, one-hot |
| Evidence | 12 | Review stars; submitters; submissions; count and share of pathogenic, uncertain and benign calls |
| History | 4 | Past changes, months since last change, months observed, change rate, all over 6 months |
| Variant | 14 | Molecular consequence, variant type, number of conditions |

### C. Discrete-Time Hazard Model

Following the landmark approach [12], the model estimates the monthly hazard

$$h_k(\mathbf{x}) = \Pr(T = k \mid T \geq k, \mathbf{x}), \qquad k = 1, \ldots, 6.$$

A variant at risk at $c$ contributes one training row for each month it stays under observation, labelled 1 in the month the change occurs. A single gradient-boosted classifier [13], [20] takes $\mathbf{x}$ and $k$ as input, so one model covers all six horizons. The probability of a change within $K$ months is

$$F_K(\mathbf{x}) = 1 - \prod_{k=1}^{K} \bigl(1 - h_k(\mathbf{x})\bigr),$$

and variants are ranked by $F_3$.

About one row in a thousand is an event. All event rows are kept, and the remaining rows are sampled at 0.5% with a weight of 200, which keeps the hazard estimate unbiased. Hyperparameters were fixed before evaluation: 100 boosting iterations, at most 7 leaves per tree, at least 150 samples per leaf, an L2 penalty of 30 and a learning rate of 0.05. Platt scaling [15] on the three most recent months recalibrates the output.

### D. Evaluation Protocol

Evaluation uses a rolling origin, shown at the bottom of Fig. 1. For each test month $c$, the model is trained on prediction months up to $c-4$, calibrated on months $c-3$ to $c-1$, and applied to the full risk set at $c$. The nine test months run from January to September 2026, with outcomes followed to December 2026.

Two design choices, the length of the history window and the inclusion of the variant features, were fixed on 2025 data from a random 10% of genes. A change was kept only if it improved both the C-index and recall at 5%. All test months fall in 2026, so the evaluation covers all 20,251 genes.

The model is compared with four baselines: a constant score; the historical change rate of the current group, equivalent to a first-order Markov model over groups [8]; logistic regression on the same 35 features; and the boosted model without the variant features. Four metrics are reported. Uno's C-index [10] at six months and the AUC for a change within three months measure the ranking as a whole. Lift is the three-month average precision divided by the event rate. Recall at 5% is the fraction of all three-month changes that fall among the top 5% of the ranking, and is the closest match to how a curation team would use the queue. Metrics are averaged over the test months, and 95% confidence intervals are obtained from 200 replicates of a cluster bootstrap over genes.

## V. Results

### A. Overall Performance

Table II compares the five methods. The proposed model is best on every metric, with a C-index of 0.786 and recall at 5% of 28.5%. The current-group baseline reaches 0.589 and 15.2%; it captures differences in stability between groups but nothing about individual variants. Logistic regression on the same features reaches a C-index of 0.664, so much of the gain comes from interactions between features that the trees can represent. Removing the variant features lowers the C-index to 0.691 but leaves lift almost unchanged, which shows that these features mainly improve the ordering below the top of the ranking.

**Table II.** Ranking performance over nine test months, January to September 2026. Brackets give 95% confidence intervals.

| Method | C-index | AUC | Lift | Recall@5% |
|---|---|---|---|---|
| Constant | 0.500 | 0.500 | 1.0 | 5.0 |
| Current group | 0.589 [0.582, 0.595] | 0.608 | 1.7 | 15.2 [14.1, 16.3] |
| Logistic regression | 0.664 [0.654, 0.673] | 0.671 | 3.4 | 23.1 [22.2, 24.1] |
| Boosted, no variant features | 0.691 [0.684, 0.698] | 0.701 | 5.1 | 24.2 [23.1, 25.3] |
| **Proposed** | **0.786 [0.781, 0.789]** | **0.790** | **5.2** | **28.5 [27.5, 29.8]** |

Fig. 3 shows recall as the review budget grows from 0 to 25% of variants. The proposed model is above every baseline at every review depth. At 25% of variants it recovers 73.2% of changes, against 53–56% for the other learned models. Precision at 5% is 1.6%, against an event rate of 0.28%.

### B. Generalisation to Unseen Genes

Genes were split into five random folds. For each fold, one model was trained with the fold's genes and one without them, and both were scored on that fold. In every fold the two models differed by at most one percentage point in recall at 5% and 0.002 in C-index. A single model can therefore be applied to every gene in ClinVar, including genes added after training.

### C. Performance by Type of Change

Over the test period, 77.6% of changes moved a variant into the conflicting group, 11.2% resolved a conflict, and 10.9% were moves between uncertain and definitive groups. A laboratory submitted on the variant for the first time in the same release for 71.8% of changes.

Fig. 4a gives recall at 5% for each type of change next to its share of all changes. Conflicts that resolved to pathogenic make up 3.1% of changes, and 99.0% of them were in the top 5% before they occurred. A variant becoming conflicting, the largest type, has a recall of 27%. Recall is lowest for moves out of an established group, 3% for pathogenic to uncertain and 7% for benign to uncertain; together these are about 2% of changes. Fig. 4b shows recall rising with the number of submitters, from 19.1% for one submitter to 30.9% for two to four and 68.2% for five or more. Recall is 43.9% for variants already in group C and 59.1% for intronic and splice variants.

### D. Feature Importance

Fig. 5 combines ablation, in which each feature group is removed and the model retrained, with mean absolute SHAP values [14]. Removing the evidence features causes the largest drop in recall at 5%, 3.9 points, so these features drive the top of the ranking. Removing the variant features causes the largest drop in C-index, 0.102, so they drive the ordering of the cohort as a whole. Removing the label or the history features changes neither metric by more than 0.2 points. The benign label still ranks sixth by SHAP value; its information is also contained in the counts of benign, uncertain and pathogenic calls, which is why removing it costs nothing. Missense consequence is the most important single feature.

### E. Ranking Stability and Review Workload

On average, 95.1% of the top 5% in one month were still in the top 5% the next month, and 92.2% of the changes the model recovered had been in its top 5% in each of the three preceding months. After an initial review, a team covering all of ClinVar would see about 10,000 new entries per month, and a laboratory that filters to its own genes would see a small fraction of that. Recall on bulk re-submissions, at 28.5%, matched recall on other submitter-driven changes, at 28.4%.

## VI. Discussion

Most changes in ClinVar come from submitters disagreeing, and the disagreement builds up in the archive before the summary classification moves. Submissions accumulate, calls split, and the variant is often of a type that laboratories find hard to classify, such as a missense variant. These are the features the model weights most in Fig. 5. Gene identity is not used, so one model covers every gene.

A laboratory or expert panel would filter the queue to its own genes, review the top-ranked variants once, and then review the new entries each month. Each entry links to the submissions behind it, so a curator can see why a variant was ranked highly. The web application built on the archive provides this view.

The archive is useful apart from the model. It reproduces what ClinVar reported on any past date, which supports audits, the reproduction of earlier reports and decisions about re-contacting patients. The breakdown in Section V-C is relevant to any work that models variant interpretation: most monthly changes are new conflicts between submitters, and about one in ten is a move between uncertain and definitive groups.

**Limitations and future work.** The model uses only ClinVar's release history. Recall is lowest for changes driven by evidence from outside ClinVar, such as a new publication, a functional assay or revised population frequencies; moves from uncertain to pathogenic, with a recall of 14%, are the clearest case. Time-aligned external sources such as population frequencies, functional scores, missense predictors and literature counts can be joined to the archive without leakage and are the most direct extension. Further extensions are a competing-risks model that predicts the direction of a change, tracking of moves within groups, evaluation over more years as releases accumulate, and periodic recalibration so that predicted probabilities can be read as absolute risks.

## VII. Conclusion

This paper rebuilt 48 monthly ClinVar releases into a point-in-time archive and trained a discrete-time survival model on it that ranks 4.6 million variants by how soon their classification is likely to change. The ranking concentrates future changes at the top, works equally well on genes outside its training data and changes little from month to month, which makes it usable as a re-review queue for laboratories and expert panels. The code is publicly available.

---

## References

*(IEEE style. Entries marked [verify] need their full bibliographic details checked before submission.)*

[1] M. J. Landrum *et al.*, "ClinVar: improvements to accessing data," *Nucleic Acids Res.*, vol. 48, no. D1, pp. D835–D844, 2020.
[2] S. Richards *et al.*, "Standards and guidelines for the interpretation of sequence variants: a joint consensus recommendation of the ACMG and AMP," *Genet. Med.*, vol. 17, no. 5, pp. 405–424, 2015.
[3] S. V. Tavtigian *et al.*, "Modeling the ACMG/AMP variant classification guidelines as a Bayesian classification framework," *Genet. Med.*, vol. 20, no. 9, pp. 1054–1060, 2018.
[4] J. L. Deignan *et al.*, "Points to consider in the reevaluation and reanalysis of genomic test results: a statement of the ACMG," *Genet. Med.*, vol. 21, no. 6, pp. 1267–1270, 2019.
[5] J. Mersch *et al.*, "Prevalence of variant reclassification following hereditary cancer genetic testing," *JAMA*, vol. 320, no. 12, pp. 1266–1274, 2018.
[6] V. Favalli *et al.*, "Machine learning-based reclassification of germline variants of unknown significance: the RENOVO algorithm," *Am. J. Hum. Genet.*, vol. 108, no. 4, pp. 682–695, 2021.
[7] E. Bonetti, G. Tini, and L. Mazzarella, "Accuracy of RENOVO predictions on variants reclassified over time," *J. Transl. Med.*, vol. 22, Art. no. 713, 2024.
[8] [verify] Ruscheinski *et al.*, reclassification dynamics of ClinVar variants, *bioRxiv*, 2023 (doi:10.1101/2023.01.24.525342).
[9] W. Li, X. Li, E. Lavallee, A. Saparov, M. Zitnik, and C. Cassa, "From text to translation: using language models to prioritize variants for clinical review," medRxiv, 2024, doi: 10.1101/2024.12.31.24319792.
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
[22] J. Cho and H. Garcia-Molina, "Estimating frequency of change," *ACM Trans. Internet Technol.*, vol. 3, no. 3, pp. 256–290, 2003.
[23] C. Olston and S. Pandey, "Recrawl scheduling based on information longevity," in *Proc. WWW*, 2008, pp. 437–446, doi: 10.1145/1367497.1367557.
[24] K. Radinsky and P. N. Bennett, "Predicting content change on the web," in *Proc. WSDM*, 2013, pp. 415–424, doi: 10.1145/2433396.2433448.
[25] K. Suresh, C. Severn, and D. Ghosh, "Survival prediction models: an introduction to discrete-time modeling," *BMC Med. Res. Methodol.*, vol. 22, Art. no. 207, 2022, doi: 10.1186/s12874-022-01679-6.

---

## Figure captions

**Fig. 1.** System overview. Top: monthly ClinVar releases are reduced and loaded into the point-in-time archive, features are computed as of prediction month *c*, and the survival model produces a ranked review queue. Bottom: the rolling schedule applied to each test month *c*, January to September 2026.

**Fig. 2.** Number of variants changing classification group in each monthly ClinVar release, January 2023 to December 2026, on a log scale. Orange bars mark bulk re-submissions by single laboratories and a ClinVar-wide relabelling in April 2023. The dashed line is the median release. The shaded region is the test period.

**Fig. 3.** Recall against the fraction of variants reviewed in order of predicted risk, averaged over the nine test months. Recall is the share of all group changes within three months that fall inside the reviewed fraction. The marked point is the proposed model at 5%.

**Fig. 4.** Recall at 5% by subgroup. (a) By type of change; grey bars give each type's share of all changes. (b) By number of submitters at prediction time; the dashed line marks the 5% expected from random review.

**Fig. 5.** What drives the ranking. (a) Change in recall at 5% and (b) change in C-index when each feature group is removed and the model retrained. (c) The ten features with the largest mean absolute SHAP value, coloured by feature group.
