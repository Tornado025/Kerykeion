import system from "./assets/paper/fig1_system.svg"
import monthly from "./assets/paper/fig2_monthly_changes.svg"
import gain from "./assets/paper/fig3_gain_curve.svg"
import types from "./assets/paper/fig4_change_types.svg"
import drivers from "./assets/paper/fig5_drivers.svg"

// Results of the all-gene study, as reported in the paper (Table 2 and Figs. 1-5).
// These are fixed research results, not values computed from this app's database.
const methods: [name: string, cIndex: string, auc: string, lift: string, recall: string][] = [
	["Constant (random order)", "0.500", "0.500", "1.0", "5.0%"],
	["Current group", "0.589 (0.582–0.595)", "0.608", "1.7", "15.2% (14.1–16.3)"],
	["Logistic regression", "0.664 (0.654–0.673)", "0.671", "3.4", "23.1% (22.2–24.1)"],
	["Proposed model", "0.786 (0.781–0.789)", "0.790", "5.2", "28.5% (27.5–29.8)"],
	["Without evidence features", "0.772", "0.778", "3.8", "24.6%"],
	["Without variant features", "0.683", "0.698", "4.9", "26.9%"],
]
function Figure({ src, alt, small, children }: { src: string; alt: string; small?: boolean; children: string }) {
	return (
		<figure className={small ? "paper-figure small" : "paper-figure"}>
			<img src={src} alt={alt} />
			<figcaption>{children}</figcaption>
		</figure>
	)
}
export function PaperResults() {
	return (
		<section aria-labelledby="all-gene-results">
			<h2 id="all-gene-results">Research results: all genes</h2>
			<p>
				The study covers 4.6 million variants in 20,251 genes over 48 monthly ClinVar releases, January 2023 to
				December 2026. The model ranks variants by the chance that their classification group changes within 3
				months. It was tested on nine starting months, January to September 2026, using only data available
				at each one.
			</p>
			<div className="outlook-figures">
				<div className="outlook-figure">
					<strong>28.5%</strong>
					<span>of changes found by reviewing the top 5% of variants (random: 5%)</span>
				</div>
				<div className="outlook-figure">
					<strong>0.786</strong>
					<span>C-index: how often the variant ranked higher changes first (random: 0.5)</span>
				</div>
				<div className="outlook-figure">
					<strong>73.2%</strong>
					<span>of changes found by reviewing the top 25% of variants</span>
				</div>
			</div>
			<h3>Compared with simpler methods</h3>
			<div
				className="table-wrap"
				role="region"
				aria-label="All-gene results; scroll horizontally for more columns"
				tabIndex={0}
			>
				<p className="table-hint">Scroll horizontally to see all columns.</p>
				<table>
					<caption className="sr-only">All-gene results by method</caption>
					<thead>
						<tr>
							<th>Method</th>
							<th>C-index</th>
							<th>AUC (3 months)</th>
							<th>Lift</th>
							<th>Changes found in top 5%</th>
						</tr>
					</thead>
					<tbody>
						{methods.map(([name, ...values]) => (
							<tr key={name} className={name === "Proposed model" ? "paper-best" : undefined}>
								<td>{name}</td>
								{values.map((v, i) => (
									<td key={i}>{v}</td>
								))}
							</tr>
						))}
					</tbody>
				</table>
			</div>
			<p className="subtle">
				Averages over the nine test months. Brackets give 95% confidence intervals. The last two rows retrain the
				model with one group of features removed. Changes are rare: 0.28% of variants change within 3 months, and
				1.6% of those in the top 5% do.
			</p>
			<Figure
				small
				src={gain}
				alt="Line chart of changes found against variants reviewed. The proposed model finds 28.5% of changes at 5% reviewed and stays above logistic regression, current group and constant."
			>
				Changes found as more variants are reviewed, highest risk first.
			</Figure>
			<h3>Which changes the model finds</h3>
			<p>
				Most changes (77.6%) are variants becoming conflicting, usually because another lab submits a different
				classification. The model finds 27% of these in its top 5%. It finds 99% of conflicts that end as
				pathogenic, but only 14% of changes from uncertain to pathogenic. It does better on variants with more
				submitters.
			</p>
			<Figure
				small
				src={types}
				alt="Bar charts. Recall in the top 5% by type of change, with each type's share of all changes, and by number of submitters: 19% for one, 31% for two to four, 68% for five or more."
			>
				Share of changes found in the top 5%, by type of change and by number of submitters.
			</Figure>
			<h3>What drives the ranking</h3>
			<p>
				Evidence features, such as the number of submissions and how they are split, matter most at the top of the
				list. Variant features, such as whether it is missense, matter most for the overall order. The gene is not
				used, and in a five-fold test the model did as well on genes it had not been trained on.
			</p>
			<Figure
				src={drivers}
				alt="Three charts: loss in recall at 5% and in C-index when each feature group is removed, and the ten most important features, led by whether the variant is missense."
			>
				Effect of removing each feature group, and the ten features with the largest SHAP values.
			</Figure>
			<h3>How often ClinVar changes</h3>
			<Figure
				small
				src={monthly}
				alt="Bar chart on a log scale of variants changing group in each monthly release from January 2023 to December 2026, with bulk re-submissions highlighted and the test period shaded."
			>
				Variants changing group in each release (log scale). Orange marks bulk re-submissions and a ClinVar-wide
				relabelling. The dashed line is the median, 1,816. The shaded area is the test period.
			</Figure>
			<h3>How the study works</h3>
			<Figure
				src={system}
				alt="Diagram: ClinVar releases feed a point-in-time archive, then features, the hazard model and a ranked review queue. Below, the schedule: train up to four months before, calibrate on the next three, predict, then follow up for six months."
			>
				From monthly releases to a ranked review queue, and the schedule used for each test month.
			</Figure>
		</section>
	)
}
