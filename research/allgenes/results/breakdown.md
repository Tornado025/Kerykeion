# Where the final model works and where it doesn't

Top-5% catch = share of the group's 3-month label changes that fall in the overall top 5% (one ranking over all variants). C-index is within the group. Averages over Jan-Sep 2026; development genes excluded.

## By starting label

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| uncertain | 2,043,996 | 6,214.7 | 0.30% | 60% | 33.8% | 0.759 |
| benign | 1,199,171 | 1,813.4 | 0.15% | 17% | 11.6% | 0.784 |
| pathogenic | 295,126 | 1,222.6 | 0.41% | 12% | 10.9% | 0.741 |
| conflicting | 137,729 | 1,161.3 | 0.84% | 11% | 39.4% | 0.706 |

## By review stars

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| 1 | 2,994,935 | 6,674.1 | 0.22% | 64% | 25.1% | 0.764 |
| 2 | 575,715 | 3,370.7 | 0.58% | 32% | 34.6% | 0.768 |
| 0 | 92,814 | 316.2 | 0.34% | 3% | 18.0% | 0.693 |
| 3 | 12,535 | 51.0 | 0.41% | 0% | 12.4% | 0.656 |
| 4 | 24 | 0.0 | 0.00% | 0% | 0.0% | nan |

## By submitters

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| 1 | 2,890,311 | 5,299.7 | 0.18% | 51% | 20.0% | 0.738 |
| 2-4 | 676,737 | 4,170.3 | 0.62% | 40% | 29.2% | 0.72 |
| 5+ | 108,975 | 942.0 | 0.86% | 9% | 66.8% | 0.802 |

## By consequence

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| missense | 2,143,677 | 6,812.6 | 0.32% | 65% | 20.5% | 0.753 |
| intronic_splice | 552,864 | 1,585.4 | 0.29% | 15% | 56.0% | 0.815 |
| synonymous | 646,345 | 942.6 | 0.15% | 9% | 45.3% | 0.831 |
| frameshift | 121,159 | 280.6 | 0.23% | 3% | 21.9% | 0.725 |
| utr | 74,762 | 276.7 | 0.37% | 3% | 3.6% | 0.714 |
| nonsense | 84,524 | 264.2 | 0.31% | 2% | 22.5% | 0.706 |
| inframe_indel | 28,876 | 186.7 | 0.65% | 2% | 25.7% | 0.604 |
| other | 23,814 | 63.3 | 0.27% | 1% | 20.2% | 0.729 |

## By variant type

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| snv | 3,421,202 | 9,526.6 | 0.28% | 92% | 28.2% | 0.788 |
| deletion | 131,447 | 404.1 | 0.31% | 4% | 25.4% | 0.755 |
| other | 36,550 | 217.3 | 0.60% | 2% | 23.8% | 0.755 |
| duplication | 59,589 | 196.2 | 0.33% | 2% | 25.8% | 0.765 |
| insertion | 27,233 | 67.8 | 0.25% | 1% | 26.0% | 0.695 |

## By gene size

| Group | Variants per month | Changes per month | 3-month change rate | Share of all changes | Top-5% catch | C-index |
|---|---|---|---|---|---|---|
| 1,000-4,999 | 1,218,832 | 4,716.9 | 0.39% | 45% | 28.9% | 0.783 |
| 100-999 | 1,583,607 | 3,730.2 | 0.24% | 36% | 25.5% | 0.779 |
| 5,000+ | 386,749 | 1,809.3 | 0.47% | 17% | 30.9% | 0.773 |
| <100 variants | 486,834 | 155.6 | 0.03% | 2% | 20.5% | 0.741 |

## Genes with at least 50 changes (402 genes; median top-5% catch 29.0%)

| Best | Changes | Catch | | Worst | Changes | Catch |
|---|---|---|---|---|---|---|
| NBEAL2 | 81 | 75% | | ATP8B1 | 61 | 1% |
| NPHP4 | 134 | 72% | | ABL1 | 52 | 2% |
| VCL | 67 | 70% | | TCF20 | 51 | 3% |
| MLH1 | 298 | 70% | | VCAN | 337 | 3% |
| NEXN | 60 | 69% | | RUNX1 | 295 | 3% |
| PKP2 | 94 | 64% | | ASXL1 | 74 | 4% |
| FOCAD | 52 | 64% | | KMT2C | 67 | 4% |
| MYH6 | 142 | 60% | | DSPP | 58 | 5% |
| TTC21B | 70 | 60% | | TNC | 52 | 5% |
| HSPG2 | 54 | 59% | | RANBP2 | 78 | 5% |
