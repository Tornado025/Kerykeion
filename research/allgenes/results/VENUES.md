# Where to submit (checked 6 December 2026)

The paper sits between clinical genomics, health informatics and applied ML. Below are the realistic targets, easiest first within each group. Dates marked "expected" follow last year's pattern and are **not yet announced**; check the official page before planning around them.

## Best fits, in order

| Venue | What to submit | Deadline | Why it fits / how hard |
|---|---|---|---|
| **ASHG 2027** (Nashville, 26–30 Oct 2027) | Abstract (poster or talk) | Expected early June 2027 (2024 and 2025 were both 10 June) | The audience is the people who curate ClinVar. Abstract only, high acceptance for posters. The presenting author must attend in person. Easiest route to the right audience. |
| **AMIA 2027 Annual Symposium** (Nov 2027) | Full paper, or podium/poster abstract | Expected about March 2027 (the 2026 manuscript deadline was 10 March 2026) | Health-informatics venue. Values a clean evaluation and practical use ("review queue for curators"). Abstracts are much easier than papers. Student paper competition. |
| **ACM BCB 2027** | Regular or short paper, or poster | Expected late Feb–March 2027 (2026: full paper 8 March, late posters 20 May) | ACM proceedings. Moderate bar. Short papers and posters are realistic for a first submission. |
| **MLHC 2027** (Zurich, about 11 Aug 2027) | Research paper (PMLR), or 2-page clinical abstract (non-archival) | About 16 April 2027 (third-party listing) | ML-for-health audience. The research track is competitive. The clinical abstract track is easy and non-archival, so the full paper can still go elsewhere. |
| **IEEE BIBM 2027** workshops | Workshop paper (IEEE proceedings) | Expected about September 2027 (2026 workshops: 27 Sept). Main track about July. | Workshops such as scalable ML for biomedical data are easy-ish and come with IEEE proceedings. |
| **PSB 2028** (Hawaii, Jan 2028) | Paper in a relevant session (e.g. precision medicine) | Expected about August 2027 | Archival, open access, peer-reviewed. Depends on a session matching the topic, so check the 2028 session list when it appears (about spring 2027). |

## Harder, or less obvious fits

- **ISMB/ECCB 2027** (Copenhagen, 18–22 July 2027). The proceedings deadline is about **14 January 2027**: too soon, and very competitive. The poster and abstract track (about April) is realistic.
- **CHIL 2027.** The deadline is usually early February. Competitive and ML-methods heavy.
- **CODS-COMAD** (ACM India data science / data management). Only worth it if a database or data-engineering angle is wanted: the 48-release pipeline and point-in-time feature store. Deadline not yet announced.

## Journals (no deadline; often a better home for the full story)

- ***Database: The Journal of Biological Databases and Curation*** (OUP). Directly about curation of biological databases. A good fit for "which records will change next".
- ***Genetics in Medicine Open*** / ***Human Mutation***. Clinical-genomics readers; the same audience as ASHG.
- ***JAMIA Open*** or ***Bioinformatics Advances***. Informatics and methods.

## Suggested plan

1. **Short paper or abstract first.** Submit an ACM BCB short paper (about March) or an AMIA abstract (about March). The results are complete and Table 1 plus Figures 1–5 already fit a short-paper format.
2. **ASHG abstract** in June 2027, to reach curators directly.
3. **Full journal paper** (*Database* or *Genetics in Medicine Open*) with the full secondary analyses: bulk re-submissions, the miss analysis and the curation-workload numbers.

## Closest related work (for the related-work section)

- **Ruscheinski et al. 2023** (bioRxiv): Markov chains over ClinVar classification histories. This is our "change rate of the current group" baseline.
- **RENOVO** (2021) and its 2024 follow-up (*J Transl Med*): predicts *what* a VUS will become, and checked those predictions against later reclassifications. It does not predict *when*.
- **ClinVar-BERT / language models on submission text** (*Genome Medicine* 2026; medRxiv Feb 2026): prioritise VUS for review from submission text. This is complementary: it uses free text, which we drop.
- **Analyses of VUS reclassification rates**: reclassification is linear and slow while VUS reporting grows about 30× faster. This is the motivation: curators need a queue.
- **arXiv 2611.07054** (Nov 2026), "Reclassification Is All You Missed": surfaces reinterpretation need from online health communities. Recent and adjacent; read before submitting.

We found no published model that uses ClinVar's own release history to predict *when* a variant's classification will change. That is the novelty claim. Re-check just before submission.

### Sources
- [AMIA events (2026 Annual Symposium call)](https://amia.org/education-events/amia-2026-annual-symposium/call-participation)
- [ACM BCB call for papers](https://acmbcb.hosting.acm.org/call_for_papers.php)
- [Computational biology deadlines aggregator](https://conferences.databio.org/)
- [ISMB/ECCB 2027](https://www.iscb.org/ismbeccb2027) and the [Pubrica guide to ISMB/ECCB 2027](https://pubrica.com/insights/calls-and-conferences/ismb-eccb-2027-intelligent-systems-for-molecular-biology-european-conf/)
- [MLHC (myhuiban listing)](https://www.myhuiban.com/conference/6012)
- [IEEE BIBM 2026 workshops](https://www3.cs.stonybrook.edu/~bibm2026/CallforWorkshopProposals.html)
- [PSB call for papers](https://psb.stanford.edu/callfor/papers)
- [ASHG abstract submissions](https://ashgmeeting.ashg.org/programs/abstract-submissions/)
- [CHIL call for papers](https://chilconference.org/call-for-papers.html)
- [Ruscheinski et al., reclassification dynamics](https://www.biorxiv.org/content/10.1101/2023.01.24.525342v1.full)
- [RENOVO follow-up](https://link.springer.com/article/10.1186/s12967-024-05508-w)
- [Language models to prioritise variants for review](https://link.springer.com/article/10.1186/s13073-026-01661-7)
- [Language models and VUS evidence gaps](https://www.medrxiv.org/content/10.64898/2026.02.28.26347206v1.full)
- [arXiv 2611.07054](https://arxiv.org/pdf/2611.07054)
