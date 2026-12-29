import { createContext, useContext, useEffect, useState } from "react"
import type { ReactNode } from "react"
import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useSearchParams } from "react-router-dom"
import { useResource } from "./api"
import { AccountMenu, PrivacyHelp } from "./Auth"
import { PaperResults } from "./PaperResults"
import type {
	Release,
	Gene,
	Variant,
	Group,
	Detail,
	Model,
	Queue,
	Health,
	GraphRow,
	Outlook as OutlookData,
	OutlookForecast,
	Outcome,
} from "./types"

export const labels: Record<Group, string> = {
	P: "Pathogenic group",
	V: "Uncertain significance",
	B: "Benign group",
	C: "Conflicting",
	O: "Other / unknown",
}
const fmt = (v?: number) => Number(v || 0).toLocaleString()
export const percent = (v: number | null | undefined) => (v == null ? "—" : (v * 100).toFixed(1) + "%")
const ReleaseContext = createContext<{ releases: Release[]; rid: number | null; refresh: () => void }>({
	releases: [],
	rid: null,
	refresh: () => {},
})
const useRelease = () => useContext(ReleaseContext)
function useModels() {
	return useResource<Model[]>("/models?compact=true")
}
export function Message({
	children,
	error = false,
	retry,
}: {
	children: ReactNode
	error?: boolean
	retry?: () => void
}) {
	return (
		<div className={error ? "message error" : "message"} role={error ? "alert" : "status"}>
			{children}
			{retry && (
				<div>
					<button className="text-action" onClick={retry}>
						Try again
					</button>
				</div>
			)}
		</div>
	)
}
function Loading() {
	return (
		<div className="loading-line" role="status">
			Reading archived records…
		</div>
	)
}
function Fact({ name, value }: { name: string; value: ReactNode }) {
	return (
		<div>
			<dt>{name}</dt>
			<dd>{value}</dd>
		</div>
	)
}
export function monthName(label: string) {
	if (!/^\d{4}-\d{2}$/.test(label)) return label
	const [y, m] = label.split("-").map(Number)
	return new Intl.DateTimeFormat("en", { month: "long", year: "numeric", timeZone: "UTC" }).format(
		new Date(Date.UTC(y, m - 1, 1)),
	)
}
function pageOffset(params: URLSearchParams) {
	const n = Number(params.get("offset"))
	return Number.isSafeInteger(n) && n >= 0 ? n : 0
}
function QueuePager({ count, size }: { count: number; size: number }) {
	const [p, setP] = useSearchParams(),
		offset = pageOffset(p)
	const go = (n: number) => {
		const next = new URLSearchParams(p)
		next.set("offset", String(n))
		setP(next)
	}
	return (
		<nav className="pagination" aria-label="Result pages">
			<button className="text-action" disabled={!offset} onClick={() => go(Math.max(0, offset - 100))}>
				Previous page
			</button>
			<span role="status">
				{size ? offset + 1 : 0}–{offset + size} of {fmt(count)}
			</span>
			<button className="text-action" disabled={offset + size >= count} onClick={() => go(offset + 100)}>
				Next page
			</button>
		</nav>
	)
}
function ReleasePicker() {
	const { releases, rid } = useRelease()
	const [params, setParams] = useSearchParams()
	const [historyOpen, setHistoryOpen] = useState(false)
	if (!releases.length) return null
	const latest = releases.at(-1)!,
		selected = releases.find((r) => r.release_id === rid) || latest,
		historical = selected.release_id !== latest.release_id
	const month = monthName
	const choose = (value: string) => {
		const p = new URLSearchParams(params)
		if (value === "latest") p.delete("release")
		else p.set("release", value)
		p.delete("model")
		p.delete("offset")
		setParams(p)
	}
	return (
		<section className={"release-switcher" + (historical ? " is-historical" : "")} aria-label="Data snapshot">
			<div className="snapshot-bar">
				<p className="snapshot-status">
					{historical ? "Historical view" : "Latest data"}
					<span className="snapshot-date">{month(selected.label)}</span>
				</p>
				<div className="snapshot-actions">
					{historical && (
						<button
							className="text-action"
							onClick={() => {
								choose("latest")
								setHistoryOpen(false)
							}}
						>
							Return to latest
						</button>
					)}
					<button
						className="text-action history-toggle"
						aria-expanded={historyOpen}
						aria-controls="historical-release-controls"
						onClick={() => setHistoryOpen((x) => !x)}
					>
						{historyOpen ? "Hide historical releases" : "View historical release"}
					</button>
				</div>
			</div>
			{historyOpen && (
				<div className="history-controls" id="historical-release-controls">
					<div className="release-control">
						<label htmlFor="release">Historical release</label>
						<select
							id="release"
							value={historical ? String(rid) : "latest"}
							onChange={(e) => choose(e.target.value)}
						>
							<option value="latest">Latest — {month(latest.label)}</option>
							{[...releases]
								.reverse()
								.filter((r) => r.release_id !== latest.release_id)
								.map((r) => (
									<option key={r.release_id} value={r.release_id}>
										{month(r.label)}
									</option>
								))}
						</select>
					</div>
					<p className="snapshot-hint">Historical views show only information available at that release.</p>
				</div>
			)}
		</section>
	)
}
function Layout() {
	const r = useResource<Release[]>("/releases")
	const [params] = useSearchParams()
	const location = useLocation()
	useEffect(() => {
		const timer = setInterval(() => {
			if (!document.hidden && navigator.onLine) r.retry()
		}, 60000)
		return () => clearInterval(timer)
	}, [])
	useEffect(() => {
		const key = "scroll:" + location.pathname + location.search,
			target = Number(sessionStorage.getItem(key) || 0)
		let restoring = true,
			attempt = 0
		const save = () => {
			if (!restoring) sessionStorage.setItem(key, String(window.scrollY))
		}
		const timer = setInterval(() => {
			if (target > 0 && document.documentElement.scrollHeight >= target + window.innerHeight) {
				window.scrollTo(0, target)
				restoring = false
				clearInterval(timer)
			} else if (++attempt >= 20) {
				restoring = false
				clearInterval(timer)
			}
		}, 50)
		window.addEventListener("scroll", save, { passive: true })
		return () => {
			clearInterval(timer)
			window.removeEventListener("scroll", save)
		}
	}, [location.pathname, location.search])
	const releases = r.data || [],
		latest = releases.at(-1),
		requested = Number(params.get("release")),
		rid = releases.find((x) => x.release_id === requested)?.release_id || latest?.release_id || null,
		selected = releases.find((x) => x.release_id === rid)
	const scoped = (path: string) => (rid && rid !== latest?.release_id ? `${path}?release=${rid}` : path)
	useEffect(() => {
		document.getElementById("page-content")?.focus()
		const titles: Record<string, string> = {
			"/": "Explore",
			"/review-queue.html": "Review queue",
			"/model-checks.html": "Model checks",
			"/releases.html": "Release archive",
			"/earlier-predictions.html": "Earlier experiment: predictions",
			"/earlier-checks.html": "Earlier experiment: checks",
			"/gene.html": "Gene variants",
			"/variant.html": "Variant history",
		}
		document.title = `${titles[location.pathname] || "Explore"} · Kerykeion`
	}, [location.pathname])
	return (
		<ReleaseContext.Provider value={{ releases, rid, refresh: r.retry }}>
			<main className="wrap" id="main-content">
				<a className="skip-link" href="#page-content">
					Skip to content
				</a>
				<nav className="nav" aria-label="Main navigation">
					<Link className="brand brand-link" to={scoped("/")}>
						Kerykeion
					</Link>
					<div className="site-links">
						<NavLink to={scoped("/")} end>
							Explore
						</NavLink>
						<NavLink to={scoped("/review-queue.html")}>Review queue</NavLink>
						<NavLink to={scoped("/model-checks.html")}>Model checks</NavLink>
						<NavLink to={scoped("/releases.html")}>Releases</NavLink>
					</div>
				</nav>
				<AccountMenu />
				{r.error && (
					<Message error retry={r.retry}>
						We couldn’t load the release catalogue. Try again to reconnect.
					</Message>
				)}
				{!["/model-checks.html", "/earlier-checks.html"].includes(location.pathname) && <ReleasePicker />}
				<div id="page-content" tabIndex={-1}>
					<Outlet />
				</div>
				<footer>
					Release-based research prototype. Classification-change scores prioritize review; they do not
					determine clinical significance.
					<br />
					{selected?.provenance === "synthetic_fixture"
						? "Synthetic integration fixture. These are not ClinVar observations."
						: selected
							? "Source: ClinVar monthly archives, GRCh38 germline subset. Official agreement is reported per release."
							: "Configured cohort: BRCA1, BRCA2 and TP53. No published release selected."}
					<PrivacyHelp />
				</footer>
			</main>
		</ReleaseContext.Provider>
	)
}
function Home() {
	const { rid } = useRelease()
	const [search, setSearch] = useState("")
	const r = useResource<{ release: Release | null; genes: Gene[] }>("/genes" + (rid ? "?release=" + rid : ""))
	const genes = (r.data?.genes || []).filter((g) =>
		`${g.gene_symbol} ${g.description}`.toLowerCase().includes(search.toLowerCase()),
	)
	return (
		<>
			<h1>Explore ClinVar histories</h1>
			<p className="lead">
				Follow classification changes for BRCA1, BRCA2 and TP53. Choose a gene to explore variants and their
				submitted evidence.
			</p>
			<div className="home-header">
				<label className="sr-only" htmlFor="gene-search">
					Search genes
				</label>
				<input
					id="gene-search"
					className="search"
					placeholder="Search genes"
					value={search}
					onChange={(e) => setSearch(e.target.value)}
					autoComplete="off"
				/>
			</div>
			{r.loading ? (
				<Loading />
			) : r.error ? (
				<Message error retry={r.retry}>
					{r.error}
				</Message>
			) : (
				<>
					<div className="cohort-list">
						{genes.map((g) => (
							<Link
								key={g.gene_id}
								className="cohort-row"
								to={`/gene.html?symbol=${g.gene_symbol}${rid ? "&release=" + rid : ""}`}
							>
								<span>
									<span className="cohort-name">{g.gene_symbol}</span>
									<span className="brand-sub">{g.description}</span>
								</span>
								<span className="cohort-meta">
									{r.data?.release ? `${fmt(g.variants)} variants` : "Awaiting import"}
								</span>
							</Link>
						))}
					</div>
					{!genes.length && (
						<Message>
							No genes match. Try BRCA1, BRCA2 or TP53.{" "}
							<button className="text-action" onClick={() => setSearch("")}>
								Clear search
							</button>
						</Message>
					)}
					<p className="note">
						{r.data?.release
							? "Choose a gene to explore its variants at an archived release. New imports add history without replacing earlier snapshots."
							: "These genes define the initial cohort. Archived variants appear when the first complete release is accepted."}
					</p>
				</>
			)}
		</>
	)
}
function ScopedGenePage() {
	const { rid } = useRelease()
	const [params] = useSearchParams()
	return <GenePage key={`${rid}:${params.get("symbol") || "BRCA1"}`} />
}
function GenePage() {
	const { rid } = useRelease()
	const [params, setParams] = useSearchParams()
	const symbol = (params.get("symbol") || "BRCA1").toUpperCase()
	const search = params.get("search") || "",
		cls = params.get("classification") || "",
		sort = params.get("sort") === "chance" ? "chance" : "recent",
		offset = pageOffset(params)
	const [term, setTerm] = useState(search)
	useEffect(() => {
		const timer = setTimeout(() => setTerm(search), 250)
		return () => clearTimeout(timer)
	}, [search])
	const update = (key: string, value: string) => {
		const p = new URLSearchParams(params)
		if (value) p.set(key, value)
		else p.delete(key)
		if (key !== "offset") p.delete("offset")
		setParams(p, { replace: key === "search" })
	}
	const r = useResource<{
		release: Release
		variants: Variant[]
		total: number
		sort: string
		forecast_available: boolean
	}>(
		rid
			? `/genes/${encodeURIComponent(symbol)}/variants?release=${rid}&search=${encodeURIComponent(term)}&classification=${cls}&sort=${sort}&offset=${offset}`
			: null,
	)
	return (
		<>
			<Link className="back-link" to={rid ? `/?release=${rid}` : "/"}>
				Back to genes
			</Link>
			<div className="hero">
				<h1 className="symbol hero-name">{symbol}</h1>
				<div className="full-name">Variant classifications through archived releases</div>
			</div>
			{!rid ? (
				<Message>The first archive import is pending. This gene’s variants appear after publication.</Message>
			) : (
				<div className="main-row">
					<section className="gene-list-col">
						<div className="filter-row">
							<input
								className="search"
								aria-label="Search variants"
								placeholder="Search name or Variation ID"
								value={search}
								onChange={(e) => update("search", e.target.value)}
							/>
							<select
								aria-label="Classification"
								value={cls}
								onChange={(e) => update("classification", e.target.value)}
							>
								<option value="">All classifications</option>
								{Object.entries(labels).map(([k, v]) => (
									<option key={k} value={k}>
										{v}
									</option>
								))}
							</select>
							<select
								aria-label="Sort variants"
								value={sort}
								onChange={(e) => update("sort", e.target.value === "chance" ? "chance" : "")}
							>
								<option value="recent">Changed this month first</option>
								<option value="chance">Most likely to change next</option>
							</select>
						</div>
						{sort === "chance" && r.data && !r.data.forecast_available && (
							<p className="subtle">
								No forecast exists for this month, so variants are listed in the default order.
								Forecasts start in May 2026.
							</p>
						)}
						{r.loading ? (
							<Loading />
						) : r.error ? (
							<Message error retry={r.retry}>
								{r.error}
							</Message>
						) : (
							<>
								{r.data?.variants.map((v) => (
									<Link
										key={v.variant_id}
										className="gene-row"
										to={`/variant.html?id=${v.variant_id}&release=${rid}&back=${encodeURIComponent("/gene.html?" + params.toString())}`}
									>
										<div className="gene-row-top">
											<span className="symbol">{v.variant_name}</span>
											<span
												className={
													"classification " + (v.change_type === "semantic" ? "changed" : "")
												}
											>
												{labels[v.aggregate_class]}
											</span>
										</div>
										{v.change_3m != null && (
											<div
												className="chance-line"
												title="Estimated chance that the classification group changes within the next 3 months"
											>
												{percent(v.change_3m)} chance of a change within 3 months
											</div>
										)}
										<div className="variant-id">
											Variation {v.variant_id} · {fmt(v.submitter_count)} submitters
											{v.change_type === "semantic" ? " · Changed in this release" : ""}
										</div>
										{v.change_type && (
											<div className="blurb">
												{v.change_type === "semantic"
													? `${labels[v.from_class!]} to ${labels[v.to_class!]}`
													: "Review status changed"}
											</div>
										)}
									</Link>
								))}
								{!r.data?.total && (
									<Message>
										No variants match these filters.{" "}
										<button
											className="text-action"
											onClick={() => {
												const p = new URLSearchParams(params)
												;["search", "classification", "offset"].forEach((k) => p.delete(k))
												setParams(p)
											}}
										>
											Clear filters
										</button>
									</Message>
								)}
								<div className="pagination">
									<button
										className="text-action"
										disabled={!offset}
										onClick={() => update("offset", String(Math.max(0, offset - 80)))}
									>
										Previous
									</button>
									<span>
										{r.data?.total ? offset + 1 : 0}–{Math.min(offset + 80, r.data?.total || 0)} of{" "}
										{fmt(r.data?.total)}
									</span>
									<button
										className="text-action"
										disabled={offset + 80 >= (r.data?.total || 0)}
										onClick={() => update("offset", String(offset + 80))}
									>
										Next
									</button>
								</div>
							</>
						)}
					</section>
					<aside className="side-col">
						<section>
							<h2>At this release</h2>
							<dl className="facts">
								<Fact name="Release" value={r.data?.release.label || "…"} />
								<Fact name="Matching variants" value={r.data ? fmt(r.data.total) : "…"} />
								<Fact name="Assembly" value="GRCh38" />
								<Fact name="Classification channel" value="Germline" />
							</dl>
							<p className="note">
								Red marks a class-group transition from the preceding imported release. Review-only
								changes are recorded separately.
							</p>
							<p className="note">
								From May 2026, each variant also shows the model’s chance of a change within 3 months.
								Sort by “Most likely to change next” to see those first.
							</p>
						</section>
						<section>
							<h2>Reading the history</h2>
							<p className="subtle">
								A variant keeps its identity. Laboratories submit assertions, whose versions are
								observed across release intervals.
							</p>
						</section>
					</aside>
				</div>
			)}
		</>
	)
}
function SubmissionGraph({ rows, id, gene }: { rows: GraphRow[]; id: number; gene: string }) {
	const labs = Array.from(new Set(rows.map((r) => r.submitter))).slice(0, 6)
	const points = labs.map((name, i) => ({ name, x: 42 + (i * 246) / Math.max(1, labs.length - 1), y: 204 }))
	return (
		<svg
			viewBox="0 0 330 260"
			className="submission-graph"
			role="img"
			aria-label={`Graph projection: ${gene}, variation ${id} and ${labs.length} submitters`}
		>
			<line x1="165" y1="45" x2="165" y2="115" stroke="#D2D2D7" />
			{points.map((p) => (
				<line key={p.name} x1="165" y1="115" x2={p.x} y2={p.y} stroke="#D2D2D7" />
			))}
			<circle cx="165" cy="35" r="7" fill="#0071E3" />
			<text x="165" y="18" textAnchor="middle">
				{gene}
			</text>
			<circle cx="165" cy="115" r="11" fill="#1D1D1F" />
			<text x="165" y="145" textAnchor="middle">
				Variation {id}
			</text>
			{points.map((p) => (
				<g key={p.name}>
					<circle cx={p.x} cy={p.y} r="6" fill="#86868B" />
					<text x={p.x} y={p.y + 22} textAnchor="middle">
						<title>{p.name}</title>
						{p.name.length > 12 ? p.name.slice(0, 10) + "…" : p.name}
					</text>
				</g>
			))}
		</svg>
	)
}
function Provenance({ id, rid, gene }: { id: number; rid: number; gene: string }) {
	const r = useResource<GraphRow[]>(`/variants/${id}/provenance?release=${rid}`)
	return (
		<section className="section">
			<h2>Submission connections</h2>
			{r.loading ? (
				<p className="subtle">Reading the graph projection…</p>
			) : r.error ? (
				<p className="subtle">{r.error}</p>
			) : r.data?.length ? (
				<>
					<SubmissionGraph rows={r.data} id={id} gene={gene} />
					{r.data.slice(0, 12).map((g) => (
						<div className="provenance-row" key={g.accession + ":" + g.version}>
							<strong>{g.submitter}</strong>
							<br />
							{g.accession} · Local version {g.version}
							<br />
							{labels[g.classification]}
						</div>
					))}
				</>
			) : (
				<p className="subtle">No projected episodes yet. Relational history remains available.</p>
			)}
		</section>
	)
}
function Evidence({ scv, rid }: { scv: string; rid: number }) {
	const [open, setOpen] = useState(false)
	const r = useResource<{ raw: Record<string, string>; source: string }>(
		open ? `/assertions/${encodeURIComponent(scv)}/evidence?release=${rid}` : null,
	)
	const fields = [
		"Description",
		"SubmittedPhenotypeInfo",
		"ReportedPhenotypeInfo",
		"CollectionMethod",
		"OriginCounts",
		"ExplanationOfInterpretation",
	]
	return (
		<details className="evidence-toggle" onToggle={(e) => setOpen(e.currentTarget.open)}>
			<summary>View submitted evidence</summary>
			<div className="evidence-body">
				{r.loading ? (
					"Reading the historical evidence document…"
				) : r.error ? (
					r.error
				) : r.data ? (
					<>
						{fields
							.filter((k) => r.data!.raw[k] && r.data!.raw[k] !== "-")
							.map((k) => (
								<p key={k}>
									<strong>{k.replace(/([a-z])([A-Z])/g, "$1 $2")}</strong>
									<br />
									{r.data!.raw[k]}
								</p>
							))}
						<p>Source: {r.data.source}. Submitted content is not independently adjudicated.</p>
					</>
				) : null}
			</div>
		</details>
	)
}
export function outcomeText(o: Outcome, label: string) {
	switch (o.status) {
		case "changed":
			return `Changed in month ${o.month} (${monthName(targetMonth(label, o.month!))}): ${labels[o.from_class!]} to ${labels[o.to_class!]}`
		case "no_change":
			return "No change in the six months that followed"
		case "censored":
			return `Not in the archive in month ${o.month}, so the outcome is unknown`
		case "open":
			return o.observed_months
				? `No change in the ${o.observed_months} month${o.observed_months === 1 ? "" : "s"} observed so far`
				: "Too early to tell"
		default:
			return "—"
	}
}
function shortMonth(label: string) {
	const name = new Intl.DateTimeFormat("en", { month: "short", timeZone: "UTC" }).format(
		new Date(label + "-01T00:00:00Z"),
	)
	return label.endsWith("-01") ? `${name} ${label.slice(0, 4)}` : name
}
function OutlookBars({ f }: { f: OutlookForecast }) {
	// Fixed 0–5% scale so small chances look small; stretches only for larger values.
	const scale = Math.max(0.05, ...f.event_probabilities)
	return (
		<>
			<p className="outlook-scale">
				Chance of the first change in each month · bar height scale 0–{percent(scale)}
			</p>
			<div
				className="outlook-bars"
				role="img"
				aria-label={`Chance of the first change in each of the next six months: ${f.event_probabilities.map((p, i) => `${monthName(targetMonth(f.label, i + 1))} ${percent(p)}`).join(", ")}`}
			>
				{f.event_probabilities.map((p, i) => (
					<div
						className="outlook-bar"
						key={i}
						title={`${monthName(targetMonth(f.label, i + 1))}: ${percent(p)} chance of the first change`}
					>
						<span className="outlook-bar-track">
							<span className="outlook-bar-value">{percent(p)}</span>
							<span
								className="outlook-bar-fill"
								style={{ height: `${Math.max(1, (p / scale) * 100)}%` }}
							/>
						</span>
						<span className="outlook-bar-month">{shortMonth(targetMonth(f.label, i + 1))}</span>
					</div>
				))}
			</div>
		</>
	)
}
function Outlook({ id, rid }: { id: number; rid: number }) {
	const r = useResource<OutlookData>(`/variants/${id}/outlook?release=${rid}`)
	if (r.loading)
		return (
			<section className="outlook">
				<Loading />
			</section>
		)
	if (r.error)
		return (
			<section className="outlook">
				<Message error retry={r.retry}>
					{r.error}
				</Message>
			</section>
		)
	if (!r.data) return null
	const { forecast: f, history, available, release } = r.data
	const earlier = history.filter((h) => h.origin_release_id < release.release_id)
	const top = f ? Math.max(1, Math.ceil((f.priority_rank / f.population) * 100)) : 100
	return (
		<section className="outlook" aria-labelledby="outlook-title">
			<div className="outlook-head">
				<h2 id="outlook-title">Chance of a classification change</h2>
				{f && <span className="subtle">Forecast from information up to {monthName(f.label)}</span>}
			</div>
			{f ? (
				<>
					<div className="outlook-figures">
						{[
							[0, "next month"],
							[2, "next 3 months"],
							[5, "next 6 months"],
						].map(([i, text]) => (
							<div className="outlook-figure" key={i as number}>
								<strong>{percent(f.cumulative_probabilities[i as number])}</strong>
								<span>within the {text}</span>
							</div>
						))}
					</div>
					<OutlookBars f={f} />
					<p className="subtle">
						Ranked {fmt(f.priority_rank)} of {fmt(f.population)} variants this month by 3-month chance
						{top <= 10 ? ` (top ${top}%)` : ""}.{" "}
						{f.median_month
							? `Half the estimated chance is reached by ${monthName(targetMonth(f.label, f.median_month))}.`
							: f.expected_month_if_change != null
								? `If it does change within six months, the estimated wait is about ${f.expected_month_if_change.toFixed(1)} months.`
								: ""}
					</p>
					<p className="forecast-caution">
						Most variants do not change in any given six months, so small percentages are normal. This
						forecasts a change to the ClinVar record, not whether the variant causes disease.{" "}
						<Link className="text-action" to="/model-checks.html">
							How accurate is this?
						</Link>
					</p>
				</>
			) : (
				<>
					<p>
						No forecast for {monthName(release.label)}. The model needs earlier history to learn from, so
						forecasts exist only from {available.length ? monthName(available[0].label) : "—"} to{" "}
						{available.length ? monthName(available.at(-1)!.label) : "—"}.
					</p>
					{available.length > 0 && (
						<p className="subtle">
							Open this variant at a forecast month:{" "}
							{available.map((a) => (
								<Link
									key={a.release_id}
									className="available-month"
									to={`/variant.html?id=${id}&release=${a.release_id}`}
								>
									{monthName(a.label)}
								</Link>
							))}
						</p>
					)}
				</>
			)}
			{earlier.length > 0 && (
				<details className="details outlook-history" open={!f}>
					<summary>
						Earlier forecasts and what happened{" "}
						<span className="subtle">as of {monthName(release.label)}</span>
					</summary>
					<div className="table-wrap" role="region" aria-label="Earlier forecasts" tabIndex={0}>
						<table>
							<thead>
								<tr>
									<th>Forecast made</th>
									<th>Classification then</th>
									<th>Chance within 3 months</th>
									<th>What happened next</th>
								</tr>
							</thead>
							<tbody>
								{[...earlier].reverse().map((h) => (
									<tr key={h.origin_release_id}>
										<td>
											<Link to={`/variant.html?id=${id}&release=${h.origin_release_id}`}>
												{monthName(h.label)}
											</Link>
										</td>
										<td>{h.starting_class ? labels[h.starting_class] : "—"}</td>
										<td>{percent(h.cumulative_probabilities[2])}</td>
										<td>{outcomeText(h.outcome, h.label)}</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
					<p className="subtle">
						Only archive months up to {monthName(release.label)} are used, so later outcomes stay hidden in
						historical views.
					</p>
				</details>
			)}
		</section>
	)
}
function VariantPage() {
	return (
		<>
			<VariantContent />
		</>
	)
}
function VariantContent() {
	const { rid, releases } = useRelease()
	const [params] = useSearchParams()
	const id = Number(params.get("id"))
	const r = useResource<Detail>(rid && Number.isSafeInteger(id) && id > 0 ? `/variants/${id}?release=${rid}` : null)
	if (!Number.isSafeInteger(id) || id < 1)
		return (
			<Message error>
				Choose a valid variant from a gene page.{" "}
				<Link className="text-action" to="/">
					Browse genes
				</Link>
			</Message>
		)
	if (!rid) return <Message>The first archive import is pending.</Message>
	if (r.loading)
		return (
			<>
				<Loading />
			</>
		)
	if (r.error)
		return (
			<>
				<Message error retry={r.retry}>
					{r.error}
				</Message>
				<Link className="back-link" to="/">
					Browse genes
				</Link>
			</>
		)
	if (!r.data) return null
	const back = params.get("back"),
		safeBack = back && /^\/(gene|review-queue|earlier-predictions)\.html\?/.test(back) ? back : null
	const d = r.data,
		v = d.variant,
		current = d.states.find((s) => s.release_id === rid)
	return (
		<>
			<Link className="back-link" to={safeBack || `/gene.html?symbol=${v.gene_symbol}&release=${rid}`}>
				Back to{" "}
				{safeBack?.startsWith("/review-queue.html")
					? "the review queue"
					: safeBack?.startsWith("/earlier-predictions.html")
						? "earlier predictions"
						: v.gene_symbol}
			</Link>
			<div className="hero">
				<h1 className="symbol long hero-name">{v.variant_name}</h1>
				<div className="full-name">
					{v.gene_symbol} · Variation {id}
				</div>
				<div className="meta-row">
					<div className="meta-item">
						<div className="label">Observed classification</div>
						<div className="value">
							{current ? labels[current.aggregate_class] : "Not observed at this release"}
						</div>
					</div>
					<div className="meta-item">
						<div className="label">GRCh38 position</div>
						<div className="value">
							{v.chromosome}:{v.position}
						</div>
					</div>
					<div className="meta-item">
						<div className="label">Review</div>
						<div className="value">{current ? current.review_stars + " of 4 stars" : "—"}</div>
					</div>
				</div>
			</div>
			<Outlook id={id} rid={rid} />
			<details className="variant-history">
				<summary>
					Classification history <span>{releases.length} archived releases</span>
				</summary>
				<p className="snapshot-hint">
					Explore earlier interpretations. Later releases remain available to open, but their classifications
					are hidden in historical views.
				</p>
				<div className="timeline" aria-label="Observed state timeline">
					{releases.map((release) => {
						const state = d.states.find((s) => s.release_id === release.release_id)
						return (
							<Link
								aria-label={`${release.label}: ${state ? labels[state.aggregate_class] : release.release_id > rid ? "View release" : "Not observed"}`}
								key={release.release_id}
								className={"time-step " + (release.release_id === rid ? "active" : "")}
								aria-current={release.release_id === rid ? "step" : undefined}
								to={`/variant.html?id=${id}&release=${release.release_id}`}
							>
								<span>{release.label}</span>
								<span className="time-class">
									{state
										? labels[state.aggregate_class]
										: release.release_id > rid
											? "View release"
											: "Not observed"}
								</span>
							</Link>
						)
					})}
				</div>
			</details>
			<div className="detail-row">
				<div className="detail-col-left">
					<section className="section">
						<h2>Submitted interpretations</h2>
						{d.assertions.length ? (
							<ul className="interpretation-list">
								{d.assertions.map((a) => (
									<li className="assertion" key={a.scv_accession}>
										<div className="assertion-top">
											<strong>{a.submitter_name}</strong>
											<span>{labels[a.class_code]}</span>
										</div>
										<div className="assertion-meta">
											{a.scv_accession} · Local version {a.version_no}
											<br />
											{a.status_label}
											<br />
											Evaluated {a.date_evaluated || "date not supplied"} · First visible in
											release {a.first_release_id}
										</div>
										<Evidence key={`${rid}:${a.scv_accession}`} scv={a.scv_accession} rid={rid} />
									</li>
								))}
							</ul>
						) : (
							<Message>No assertions were visible at this release.</Message>
						)}
					</section>
					<section className="section">
						<h2>Recorded changes</h2>
						{d.events.length ? (
							d.events.map((e) => (
								<div className="event" key={e.event_id}>
									{labels[e.from_class]} to {labels[e.to_class]}
									<div className="subtle">
										{e.label} ·{" "}
										{e.change_type === "semantic" ? "Class group changed" : "Review-only change"}
									</div>
								</div>
							))
						) : (
							<p className="subtle">No transition has been observed through this release.</p>
						)}
					</section>
				</div>
				<aside className="detail-col-right">
					<section className="section">
						<h2>Source agreement</h2>
						<p className="subtle">
							{d.validation ? (
								<>
									Official group: {labels[d.validation.official_class]}. Reconstructed group:{" "}
									{labels[d.validation.calculated_class]}.{" "}
									{d.validation.matches
										? "The groups agree."
										: "The groups differ; this reconstruction is not an exact official match."}
								</>
							) : (
								"No official comparison at this release."
							)}
						</p>
					</section>
					<Provenance id={id} rid={rid} gene={v.gene_symbol} />
				</aside>
			</div>
		</>
	)
}
const methodNames: Record<string, string> = {
	no_change: "No-change baseline",
	conflict: "Conflict-first baseline",
	submitter_count: "Submitter-count baseline",
	recency: "Recent-submission baseline",
	logistic: "Logistic regression",
	boosted: "Boosted decision trees",
}
const methodHelp: Record<string, string> = {
	no_change:
		"Assigns every variant a score of zero. It is a reference for comparison and cannot prioritise variants.",
	conflict:
		"Places variants with a conflicting aggregate classification first. This is a fixed rule, not a trained model.",
	submitter_count:
		"Places variants with more submitting organisations first. Counts are scaled to 0–1; they are not probabilities.",
	recency:
		"Places variants with more recently observed submissions first. This is a fixed rule, not a trained model.",
	logistic: "Learns weighted relationships between archived features and later classification-group changes.",
	boosted: "Learns combinations of feature conditions using a sequence of decision trees.",
}
function RunExplanation({ model }: { model: Model }) {
	const { releases } = useRelease()
	const endpoint = releases.find((r) => r.release_id === model.origin_release_id + model.horizon)
	const learned = ["logistic", "boosted"].includes(model.model_name)
	const inputs: Record<string, string> = {
		no_change: "None (constant zero)",
		conflict: "Conflicting classification flag",
		submitter_count: "Number of submitting organisations",
		recency: "Releases since a submission was first observed",
	}
	return (
		<section className="run-explanation">
			<h2>{methodNames[model.model_name] || model.model_name}</h2>
			<p>{methodHelp[model.model_name]}</p>
			<dl className="facts">
				<Fact name="Information available at" value={model.label} />
				<Fact
					name="Compare classification against"
					value={
						endpoint?.label ||
						`${model.horizon} imported release${model.horizon === 1 ? "" : "s"} later (not yet loaded)`
					}
				/>
				<Fact
					name="Inputs"
					value={
						inputs[model.model_name] ||
						(model.feature_set === "temporal"
							? "Current snapshot plus earlier history"
							: "Current snapshot only")
					}
				/>
				<Fact
					name="Training examples"
					value={
						learned
							? `${fmt(Number(model.metadata.train_rows))} earlier variant transitions`
							: "None — fixed comparison rule"
					}
				/>
			</dl>
			<p className="subtle">
				{learned
					? model.feature_set === "temporal"
						? "Historical inputs include prior changes, submission arrivals and time since activity."
						: "Snapshot inputs include classification, review stars, assertion counts and disagreement."
					: ""}{" "}
				A higher score means higher review priority within this run. Scores are not calibrated probabilities and
				should not be compared directly across methods.
			</p>
		</section>
	)
}
function PredictionInputs({ id }: { id: number }) {
	const [open, setOpen] = useState(false)
	const r = useResource<{ features: Record<string, number>; note: string }>(
		open ? `/predictions/${id}/context` : null,
	)
	const names: Record<string, string> = {
		stars: "Review stars",
		submitters: "Submitting organisations",
		assertions: "Submitted interpretations",
		past_changes: "Earlier classification changes",
		arrivals_3: "Assertions first observed in the last 3 releases",
		releases_since_submission: "Releases since the latest observed submission activity",
		history_length: "Observed months of history",
	}
	return (
		<details className="evidence-toggle" onToggle={(e) => setOpen(e.currentTarget.open)}>
			<summary>Inputs used for this prediction</summary>
			{r.loading ? (
				<p>Loading archived inputs…</p>
			) : r.error ? (
				<p role="alert">{r.error}</p>
			) : (
				r.data && (
					<div className="evidence-body">
						{Object.entries(names)
							.filter(([key]) => key in r.data!.features)
							.map(([key, name]) => (
								<div key={key}>
									{name}: {r.data!.features[key]}
								</div>
							))}
						<p>{r.data.note}</p>
					</div>
				)
			)}
		</details>
	)
}
function targetMonth(label: string, horizon: number) {
	if (!/^\d{4}-\d{2}$/.test(label)) return `${horizon} releases later`
	const [y, m] = label.split("-").map(Number)
	return new Date(Date.UTC(y, m - 1 + horizon, 1)).toISOString().slice(0, 7)
}
function AuditPage() {
	const { rid, releases } = useRelease()
	const [params, setParams] = useSearchParams()
	const models = useModels()
	const [showOutcomes, setShowOutcomes] = useState(false)
	const horizon = Number(params.get("horizon")) === 3 ? 3 : 1
	const candidates = (models.data || []).filter((m) => m.origin_release_id === rid && m.horizon === horizon)
	const linked = models.data?.find((m) => m.model_id === Number(params.get("model")))
	useEffect(() => {
		if (linked && (linked.origin_release_id !== rid || linked.horizon !== horizon)) {
			const p = new URLSearchParams(params)
			p.set("release", String(linked.origin_release_id))
			p.set("horizon", String(linked.horizon))
			p.delete("offset")
			setParams(p, { replace: true })
		}
	}, [linked?.model_id, rid, horizon])
	const selected =
		linked ||
		candidates.find((m) => m.model_id === Number(params.get("model"))) ||
		candidates.find((m) => m.model_name === "boosted" && m.feature_set === "temporal") ||
		candidates.find((m) => m.model_name === "logistic") ||
		candidates[0]
	const mid =
			linked && (linked.origin_release_id !== rid || linked.horizon !== horizon)
				? null
				: selected?.model_id || null,
		learned = selected && ["logistic", "boosted"].includes(selected.model_name)
	const budget = [1, 5, 100].includes(Number(params.get("budget"))) ? Number(params.get("budget")) : 1
	const classification = params.get("classification") || "",
		gene = params.get("gene") || ""
	const filters = `&classification=${encodeURIComponent(classification)}&gene=${encodeURIComponent(gene)}`
	const offset = pageOffset(params)
	const q = useResource<Queue>(
		mid ? `/audit-queue?model=${mid}&budget=${budget}&limit=100&offset=${offset}${filters}` : null,
	)
	const endpoint = releases.find(
		(r) => r.release_id === (selected?.origin_release_id || 0) + (selected?.horizon || 1),
	)
	const change = (key: string, value: string) => {
		const p = new URLSearchParams(params)
		p.set(key, value)
		p.delete("offset")
		if (key === "horizon") p.delete("model")
		if (key === "model") {
			const m = models.data?.find((m) => m.model_id === Number(value))
			if (m) {
				p.set("release", String(m.origin_release_id))
				p.set("horizon", String(m.horizon))
			}
		}
		setParams(p)
	}
	return (
		<>
			<p className="scope-notice" role="note">
				Earlier experiment, kept for reproducibility. The current model is on{" "}
				<Link className="text-action" to="/review-queue.html">
					Review queue
				</Link>
				.
			</p>
			<h1>Earlier experiment: will the classification differ?</h1>
			<p className="lead">
				This first model asked a yes/no question: will a variant’s group be different one or three months later?
				History features did not improve it, which led to the current timing model.
			</p>
			<div className="panel-controls">
				<label>
					Predict ahead
					<select value={selected?.horizon || horizon} onChange={(e) => change("horizon", e.target.value)}>
						<option value="1">1 month</option>
						<option value="3">3 months</option>
					</select>
				</label>
			</div>
			{models.loading ? (
				<Loading />
			) : models.error ? (
				<Message error retry={models.retry}>
					{models.error}
				</Message>
			) : !selected ? (
				<Message>
					Predictions have not been made for this month yet.{" "}
					{models.data?.length ? (
						<>
							<br />
							Available prediction months:{" "}
							{Array.from(new Set(models.data.map((m) => m.origin_release_id))).map((id) => (
								<Link
									className="available-month"
									key={id}
									to={`/earlier-predictions.html?release=${id}`}
								>
									{releases.find((r) => r.release_id === id)?.label || id}
								</Link>
							))}
						</>
					) : (
						"They will appear after the prediction model has run."
					)}
				</Message>
			) : (
				<>
					<div className="prediction-period">
						<div>
							<span>Information used</span>
							<strong>{selected.label}</strong>
						</div>
						<div>
							<span>Predicting a change by</span>
							<strong>{endpoint?.label || targetMonth(selected.label, selected.horizon)}</strong>
						</div>
					</div>
					{!learned && (
						<p className="baseline-notice">
							You are viewing a simple comparison rule, not the trained ML model.{" "}
							{methodHelp[selected.model_name]}{" "}
							{candidates.some((m) => m.model_name === "boosted") && (
								<Link
									className="text-action"
									to={`/earlier-predictions.html?release=${selected.origin_release_id}`}
								>
									Show the ML predictions
								</Link>
							)}
						</p>
					)}
					<p className="prediction-instruction">
						The first variants in this list have the highest review priority for this method. Open a variant
						to inspect the evidence behind its current interpretation.
					</p>
					<div className="panel-controls">
						<label>
							Current classification
							<select value={classification} onChange={(e) => change("classification", e.target.value)}>
								<option value="">All classifications</option>
								{Object.entries(labels).map(([code, label]) => (
									<option key={code} value={code}>
										{label}
									</option>
								))}
							</select>
						</label>
						<label>
							Gene
							<select value={gene} onChange={(e) => change("gene", e.target.value)}>
								<option value="">All genes</option>
								{["BRCA1", "BRCA2", "TP53"].map((g) => (
									<option key={g} value={g}>
										{g}
									</option>
								))}
							</select>
						</label>
						<label>
							Show
							<select value={budget} onChange={(e) => change("budget", e.target.value)}>
								<option value="1">Highest-ranked 1%</option>
								<option value="5">Highest-ranked 5%</option>
								<option value="100">All variants</option>
							</select>
						</label>
						{mid && (
							<a
								className="text-action"
								href={`/api/audit-queue.csv?model=${mid}&budget=${budget}${filters}`}
							>
								Download list
							</a>
						)}
						<label>
							<input
								type="checkbox"
								checked={showOutcomes}
								onChange={(e) => setShowOutcomes(e.target.checked)}
							/>{" "}
							Show what happened later
						</label>
					</div>
					{q.loading ? (
						<Loading />
					) : q.error ? (
						<Message error retry={q.retry}>
							{q.error}
						</Message>
					) : (
						q.data && (
							<>
								<p className="subtle">
									{fmt(q.data.budget_count)} variants selected out of {fmt(q.data.total)} matching
									your filters. The percentage applies within this group. Showing{" "}
									{q.data.predictions.length ? offset + 1 : 0}–{offset + q.data.predictions.length}.
								</p>
								<div
									className="table-wrap"
									role="region"
									aria-label="Results table; scroll horizontally for more columns"
									tabIndex={0}
								>
									<p className="table-hint">Scroll horizontally to see all columns.</p>
									<table>
										<caption className="sr-only">
											Variants ranked for a possible future interpretation change
										</caption>
										<thead>
											<tr>
												<th>Check first</th>
												<th>Variant</th>
												<th>Gene</th>
												<th>Current classification</th>
												{showOutcomes && <th>What happened later?</th>}
											</tr>
										</thead>
										<tbody>
											{q.data.predictions.map((p) => (
												<tr key={p.prediction_id}>
													<td>{p.review_rank || p.audit_rank}</td>
													<td>
														<Link
															className="prediction-variant"
															to={`/variant.html?id=${p.variant_id}&release=${p.origin_release_id}&back=${encodeURIComponent("/earlier-predictions.html?" + params.toString())}`}
														>
															{p.variant_name}
														</Link>
														<div className="variant-id">
															Variant {p.variant_id} · Open to view evidence
														</div>
														<PredictionInputs id={p.prediction_id} />
													</td>
													<td>{p.gene_symbol}</td>
													<td>{p.aggregate_class ? labels[p.aggregate_class] : "—"}</td>
													{showOutcomes && (
														<td>
															{p.realized_label === null
																? "Not known yet"
																: p.realized_label
																	? "Interpretation changed"
																	: "No change at the comparison month"}
														</td>
													)}
												</tr>
											))}
										</tbody>
									</table>
								</div>
								<QueuePager count={q.data.budget_count} size={q.data.predictions.length} />
							</>
						)
					)}
					<details className="details">
						<summary>Technical details and comparison methods</summary>
						<div className="panel-controls">
							<label>
								Saved method
								<select value={mid || ""} onChange={(e) => change("model", e.target.value)}>
									{candidates.map((m) => (
										<option key={m.model_id} value={m.model_id}>
											{m.label} / {m.horizon} month{m.horizon === 1 ? "" : "s"} /{" "}
											{methodNames[m.model_name] || m.model_name} /{" "}
											{m.feature_set === "temporal" ? "with history" : "snapshot only"}
										</option>
									))}
								</select>
							</label>
						</div>
						<RunExplanation model={selected} />
						<a className="text-action" href={`/api/models/${mid}`} target="_blank" rel="noreferrer">
							View reproducibility details
						</a>
						{selected.model_name === "no_change" && (
							<p>Every score in this baseline is zero. The row order is just a Variation ID tie-break.</p>
						)}
					</details>
				</>
			)}
			<p className="note">
				These are experimental predictions of a future interpretation change. They do not predict whether
				someone will develop a disease.{" "}
				<Link className="text-action" to="/earlier-checks.html">
					How were these predictions checked?
				</Link>
			</p>
		</>
	)
}
function BenchmarkPage() {
	const { rid } = useRelease()
	const [showAll, setShowAll] = useState(false)
	const r = useModels()
	const learned = (r.data || []).filter(
		(m) => ["logistic", "boosted"].includes(m.model_name) && (showAll || m.origin_release_id === rid),
	)
	const summary = useResource<{
		results: {
			method: string
			feature_set: string
			horizon: number
			evaluated_months: number
			mean_average_precision: number
			mean_recall_5: number
		}[]
	}>("/experiments/summary")
	const result = (m: Model) => {
		const b = m.metrics?.budget_5
		if (!m.metrics?.evaluable || !b || b.recall == null) return "Not checked yet"
		return `${fmt(b.hits)} of ${fmt(m.metrics.positives)} changes found (${percent(b.recall)})`
	}
	return (
		<>
			<p className="scope-notice" role="note">
				Earlier experiment, kept for reproducibility. Current results are on{" "}
				<Link className="text-action" to="/model-checks.html">
					Model checks
				</Link>
				.
			</p>
			<h1>Earlier experiment: were the yes/no predictions useful?</h1>
			<p className="lead">We tested each prediction against what actually happened in a later archive.</p>
			<ol className="prediction-steps">
				<li>
					<strong>Learn from older months.</strong>
					<span>The model sees past variant information and which interpretations changed afterward.</span>
				</li>
				<li>
					<strong>Predict the next month.</strong>
					<span>It ranks variants using only information available at the chosen starting month.</span>
				</li>
				<li>
					<strong>Check the result.</strong>
					<span>
						When the later archive is available, we check how many changing variants were near the top of
						the list.
					</span>
				</li>
			</ol>
			<p>
				For example: make a list using February’s information, then check March to see which variants changed.
			</p>
			<h2>What are we building?</h2>
			<p>
				We are testing two ML methods: logistic regression and boosted decision trees. Each uses either one
				month’s information or that information plus earlier history. We have not established a reliable winner
				yet.
			</p>
			{r.loading ? (
				<Loading />
			) : r.error ? (
				<Message error retry={r.retry}>
					{r.error}
				</Message>
			) : !r.data?.length ? (
				<Message>No prediction tests have been saved yet.</Message>
			) : (
				<>
					<h2>Prediction tests for the selected month</h2>
					<label className="subtle">
						<input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> Show
						all starting months
					</label>
					<p className="subtle">
						The result asks: if we inspected the first 5% of the list, how many actual changes would we
						find? “Not checked yet” means no evaluation has been saved for that run. Loading more archives
						does not automatically train or recheck a model.
					</p>
					{!learned.length ? (
						<Message>
							No trained models for this starting month yet. Choose a later month or show all starting
							months.
						</Message>
					) : (
						<div
							className="table-wrap"
							role="region"
							aria-label="Results table; scroll horizontally for more columns"
							tabIndex={0}
						>
							<p className="table-hint">Scroll horizontally to see all columns.</p>
							<table>
								<caption className="sr-only">Trained model prediction checks</caption>
								<thead>
									<tr>
										<th>Starting month</th>
										<th>Predict ahead</th>
										<th>ML method</th>
										<th>Information used</th>
										<th>Changes found in the first 5%</th>
										<th></th>
									</tr>
								</thead>
								<tbody>
									{learned.map((m) => (
										<tr key={m.model_id}>
											<td>{m.label}</td>
											<td>
												{m.horizon} month{m.horizon === 1 ? "" : "s"}
											</td>
											<td>{methodNames[m.model_name]}</td>
											<td>
												{m.feature_set === "temporal"
													? "This month and earlier history"
													: "This month only"}
											</td>
											<td>{result(m)}</td>
											<td>
												<Link
													className="text-action"
													to={`/earlier-predictions.html?model=${m.model_id}&release=${m.origin_release_id}&horizon=${m.horizon}`}
												>
													See predicted variants
												</Link>
											</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					)}
					<details className="details">
						<summary>All experiments and technical metrics</summary>
						<p>
							Fixed rules provide a comparison: prioritise conflicting records, many submitters or recent
							submissions. The no-change rule gives everyone zero and cannot prioritise records. Average
							precision summarises how well changing variants rise toward the top; compare it only at the
							same starting month and prediction horizon.
						</p>
						<div
							className="table-wrap"
							role="region"
							aria-label="Results table; scroll horizontally for more columns"
							tabIndex={0}
						>
							<p className="table-hint">Scroll horizontally to see all columns.</p>
							<table>
								<thead>
									<tr>
										<th>Starting month</th>
										<th>Method</th>
										<th>Inputs</th>
										<th>Average precision</th>
										<th>Changes found in first 5%</th>
									</tr>
								</thead>
								<tbody>
									{r.data.map((m) => (
										<tr key={m.model_id}>
											<td>{m.label}</td>
											<td>
												<Link
													to={`/earlier-predictions.html?model=${m.model_id}&release=${m.origin_release_id}&horizon=${m.horizon}`}
												>
													{methodNames[m.model_name] || m.model_name}
												</Link>
											</td>
											<td>{m.feature_set === "temporal" ? "With history" : "One snapshot"}</td>
											<td>{percent(m.metrics?.average_precision)}</td>
											<td>{result(m)}</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					</details>
				</>
			)}
			{summary.data?.results?.length ? (
				<details className="details">
					<summary>Results across the full history</summary>
					<p className="subtle">
						Mean results over evaluated starting months after six releases of history. Models use fixed
						settings; no winner is selected from future test outcomes.
					</p>
					<div
						className="table-wrap"
						role="region"
						aria-label="Results table; scroll horizontally for more columns"
						tabIndex={0}
					>
						<p className="table-hint">Scroll horizontally to see all columns.</p>
						<table>
							<thead>
								<tr>
									<th>Method</th>
									<th>Inputs</th>
									<th>Months ahead</th>
									<th>Test months</th>
									<th>Mean average precision</th>
									<th>Mean changes found in first 5%</th>
								</tr>
							</thead>
							<tbody>
								{summary.data.results.map((x) => (
									<tr key={`${x.method}-${x.feature_set}-${x.horizon}`}>
										<td>{methodNames[x.method]}</td>
										<td>{x.feature_set === "temporal" ? "With history" : "One month"}</td>
										<td>{x.horizon}</td>
										<td>{x.evaluated_months}</td>
										<td>{percent(x.mean_average_precision)}</td>
										<td>{percent(x.mean_recall_5)}</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
				</details>
			) : null}
			<p className="note">
				The tests measure changes in our reconstructed ClinVar interpretation groups. Results are preliminary.
			</p>
		</>
	)
}
interface TimingRow {
	variant_id: number
	variant_name: string
	gene_symbol: string
	aggregate_class: Group
	review_rank: number
	change_probability: number
	expected_month_if_change: number
	median_month: number | null
	event_probabilities: number[]
	cumulative_probabilities: number[]
}
interface TimingRun {
	run_id: number
	origin_release_id: number
	label: string
	method: string
}
interface TimingQueue {
	run: TimingRun | null
	predictions: TimingRow[]
	total: number
	budget_count: number
	months: number
}
function TimingDistribution({ row, label }: { row: TimingRow; label: string }) {
	return (
		<details className="evidence-toggle">
			<summary>See possible timing</summary>
			<div className="evidence-body">
				{row.event_probabilities.map((p, i) => (
					<div key={i}>
						{targetMonth(label, i + 1)}: {percent(p)} chance of the first change
					</div>
				))}
				<p>No change within 6 months: {percent(1 - row.cumulative_probabilities[5])}.</p>
				<p>
					{row.median_month
						? `Median estimated month: ${targetMonth(label, row.median_month)}`
						: "No median change month is supported within 6 months: the estimated chance stays below 50%."}
				</p>
			</div>
		</details>
	)
}
function TimingPage() {
	const { rid } = useRelease()
	const [params, setParams] = useSearchParams()
	const runs = useResource<TimingRun[]>("/timing/runs")
	const months = [1, 3, 6].includes(Number(params.get("months"))) ? Number(params.get("months")) : 3
	const budget = [1, 5, 100].includes(Number(params.get("budget"))) ? Number(params.get("budget")) : 1
	const gene = params.get("gene") || "",
		classification = params.get("classification") || ""
	const query = `origin=${rid}&months=${months}&budget=${budget}&gene=${encodeURIComponent(gene)}&classification=${encodeURIComponent(classification)}`
	const offset = pageOffset(params)
	const r = useResource<TimingQueue>(rid ? `/timing/forecasts?${query}&limit=100&offset=${offset}` : null)
	const change = (key: string, value: string) => {
		const p = new URLSearchParams(params)
		p.set(key, value)
		p.delete("offset")
		setParams(p)
	}
	return (
		<>
			<h1>Review queue</h1>
			<p className="lead">
				Variants across all three genes, ranked by the model’s chance that their classification changes soon.
				Use it to decide which records to re-check first; each variant’s own page shows its full forecast.
			</p>
			<p className="forecast-caution">
				Read chance and waiting time together: the waiting time assumes a change occurs within six months.
			</p>
			<div className="panel-controls">
				<label>
					Compare chance within
					<select value={months} onChange={(e) => change("months", e.target.value)}>
						<option value="1">1 month</option>
						<option value="3">3 months</option>
						<option value="6">6 months</option>
					</select>
				</label>
				<label>
					Current classification
					<select value={classification} onChange={(e) => change("classification", e.target.value)}>
						<option value="">All classifications</option>
						{Object.entries(labels).map(([key, name]) => (
							<option key={key} value={key}>
								{name}
							</option>
						))}
					</select>
				</label>
				<label>
					Gene
					<select value={gene} onChange={(e) => change("gene", e.target.value)}>
						<option value="">All genes</option>
						{["BRCA1", "BRCA2", "TP53"].map((g) => (
							<option key={g}>{g}</option>
						))}
					</select>
				</label>
				<label>
					Show
					<select value={budget} onChange={(e) => change("budget", e.target.value)}>
						<option value="1">Highest-ranked 1%</option>
						<option value="5">Highest-ranked 5%</option>
						<option value="100">All variants</option>
					</select>
				</label>
			</div>
			{r.loading ? (
				<Loading />
			) : r.error ? (
				<Message error retry={r.retry}>
					{r.error}
				</Message>
			) : !r.data?.run ? (
				<Message>
					No next-change timing model was saved for this month. Available months:{" "}
					{(runs.data || []).map((run) => (
						<Link
							key={run.run_id}
							className="available-month"
							to={`/review-queue.html?release=${run.origin_release_id}`}
						>
							{run.label}
						</Link>
					))}
				</Message>
			) : (
				<>
					<div className="prediction-period">
						<div>
							<span>Information available at</span>
							<strong>{r.data.run.label}</strong>
						</div>
						<div>
							<span>Six-month forecast ends</span>
							<strong>{targetMonth(r.data.run.label, 6)}</strong>
						</div>
					</div>
					<p className="subtle">
						{fmt(r.data.budget_count)} selected from {fmt(r.data.total)} matching variants. Sorted by
						estimated chance within {months} months; filters apply before taking the percentage. Showing{" "}
						{r.data.predictions.length ? offset + 1 : 0}–{offset + r.data.predictions.length}.
					</p>
					<a className="text-action" href={`/api/timing/forecasts.csv?${query}`}>
						Download this list
					</a>
					<div
						className="table-wrap"
						role="region"
						aria-label="Results table; scroll horizontally for more columns"
						tabIndex={0}
					>
						<p className="table-hint">Scroll horizontally to see all columns.</p>
						<table>
							<caption className="sr-only">Time until the next observed change</caption>
							<thead>
								<tr>
									<th>Priority</th>
									<th>Variant</th>
									<th>Gene</th>
									<th>Current interpretation</th>
									<th>Chance within {months} months</th>
									<th>Wait if it changes within 6 months</th>
								</tr>
							</thead>
							<tbody>
								{r.data.predictions.map((row) => (
									<tr key={row.variant_id}>
										<td>{row.review_rank}</td>
										<td>
											<Link
												className="prediction-variant"
												to={`/variant.html?id=${row.variant_id}&release=${rid}&back=${encodeURIComponent("/review-queue.html?" + params.toString())}`}
											>
												{row.variant_name}
											</Link>
											<TimingDistribution row={row} label={r.data!.run!.label} />
										</td>
										<td>{row.gene_symbol}</td>
										<td>{labels[row.aggregate_class]}</td>
										<td>{percent(row.change_probability)}</td>
										<td>About {row.expected_month_if_change.toFixed(1)} months</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
					<QueuePager count={r.data.budget_count} size={r.data.predictions.length} />
				</>
			)}
			<p className="note">
				A first change still counts if the interpretation changes back later. When follow-up ends or a variant
				disappears, its later event time is unknown.{" "}
				<Link className="text-action" to="/model-checks.html">
					How accurate are the timing estimates?
				</Link>
			</p>
		</>
	)
}
type Horizon = {
	months: number
	events: number
	recall_top5: number | null
	average_precision: number | null
	coverage: number
}
type HoldoutRow = {
	origin: number
	method: string
	metrics: {
		population: number
		observed_events: number
		censored: number
		concordance: number | null
		horizons: Horizon[]
	}
}
// Release ids are monthly from January 2025 in this dataset.
const originMonth = (id: number) =>
	monthName(`${2025 + Math.floor((id - 1) / 12)}-${String(((id - 1) % 12) + 1).padStart(2, "0")}`)
const meanOf = (xs: (number | null | undefined)[]) => {
	const v = xs.filter((x): x is number => x != null)
	return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
}
function TimingResults({
	holdout,
	selected,
	development,
}: {
	holdout: HoldoutRow[]
	selected: string
	development: number[]
}) {
	const methods = ["constant_hazard", "class_hazard", selected]
	const names: Record<string, string> = {
		constant_hazard: "Overall historical change rate",
		class_hazard: "Historical rate by interpretation",
		boosted_hazard: "Calibrated timing model",
		logistic_hazard: "Calibrated timing model",
	}
	const at3 = (r: HoldoutRow) => r.metrics.horizons.find((h) => h.months === 3)
	const origins = [...new Set(holdout.map((r) => r.origin))].sort((a, b) => a - b)
	const get = (o: number, m: string) => holdout.find((r) => r.origin === o && r.method === m)
	const with3 = origins.filter((o) => {
		const x = get(o, selected)
		return x && at3(x)
	})
	const withC = origins.filter((o) => get(o, selected)?.metrics.concordance != null)
	const last = origins.length ? origins[origins.length - 1] : 0
	return (
		<>
			<h2 className="timing-findings">Measured results on later months</h2>
			<p className="subtle">
				If a lab re-checked the top 5% of variants each month, what share of the changes in the next 3 months
				would it have caught? Averages over {with3.length} starting months (
				{with3.length ? `${originMonth(with3[0])}–${originMonth(with3[with3.length - 1])}` : "—"}) with 3 months
				of follow-up. Pairs ordered correctly: averages over {withC.length} starting months.
			</p>
			<div
				className="table-wrap"
				role="region"
				aria-label="Headline results; scroll horizontally for more columns"
				tabIndex={0}
			>
				<table>
					<caption className="sr-only">Headline results</caption>
					<thead>
						<tr>
							<th>Method</th>
							<th>Changes caught in top 5% (3 months)</th>
							<th>Pairs ordered correctly</th>
							<th>Average precision (3 months)</th>
						</tr>
					</thead>
					<tbody>
						{methods.map((m) => {
							const rows = holdout.filter((r) => r.method === m)
							return (
								<tr key={m}>
									<td>{names[m] || m}</td>
									<td>{percent(meanOf(rows.map((r) => at3(r)?.recall_top5)))}</td>
									<td>{percent(meanOf(rows.map((r) => r.metrics.concordance)))}</td>
									<td>{meanOf(rows.map((r) => at3(r)?.average_precision))?.toFixed(4) ?? "—"}</td>
								</tr>
							)
						})}
					</tbody>
				</table>
			</div>
			<p className="subtle">
				Average precision looks small because only about 0.3% of variants change in a given month; a random
				ranking scores about that base rate.
			</p>
			<h2>Each test month</h2>
			<div
				className="table-wrap"
				role="region"
				aria-label="Results by starting month; scroll horizontally for more columns"
				tabIndex={0}
			>
				<table>
					<caption className="sr-only">Results by starting month</caption>
					<thead>
						<tr>
							<th>Starting month</th>
							<th>Variants</th>
							<th>First changes seen</th>
							<th>Months of follow-up</th>
							<th>Pairs ordered correctly: model / by interpretation</th>
							<th>Caught in top 5% within 3 months: model / by interpretation</th>
						</tr>
					</thead>
					<tbody>
						{origins.map((o) => {
							const m = get(o, selected)!,
								c = get(o, "class_hazard")
							const f = m.metrics.horizons.length
							return (
								<tr key={o}>
									<td>{originMonth(o)}</td>
									<td>{fmt(m.metrics.population)}</td>
									<td>{fmt(m.metrics.observed_events)}</td>
									<td>{f}</td>
									<td>
										{m.metrics.concordance == null
											? "Too little follow-up"
											: `${percent(m.metrics.concordance)} / ${percent(c?.metrics.concordance)}`}
									</td>
									<td>
										{at3(m)
											? `${percent(at3(m)!.recall_top5)} / ${percent(c && at3(c) ? at3(c)!.recall_top5 : null)} (${fmt(at3(m)!.events)} changes)`
											: "Needs 3 months of follow-up"}
									</td>
								</tr>
							)
						})}
					</tbody>
				</table>
			</div>
			<h2>What data was used</h2>
			<dl className="facts">
				<Fact name="Genes" value="BRCA1, BRCA2, TP53 (germline, GRCh38)" />
				<Fact name="Archive" value={`23 monthly ClinVar releases, Jan 2025–Nov 2026`} />
				<Fact
					name="Model choice"
					value={`Starting months ${development.map(originMonth).join(", ")}; outcomes known by May 2026`}
				/>
				<Fact
					name="Test starting months"
					value={origins.length ? `${originMonth(origins[0])}–${originMonth(last)}` : "—"}
				/>
				<Fact
					name="Training, for each test month"
					value="Every earlier starting month from Jan 2025, using outcomes up to 3 months before the test month"
				/>
				<Fact
					name="Calibration, for each test month"
					value="The 3 starting months just before the test month"
				/>
				<Fact name="Outcomes scored" value="Up to 6 months after the test month, ending at Nov 2026" />
			</dl>
		</>
	)
}
function TimingChecksPage() {
	const r = useResource<{
		ready: boolean
		selected: string
		selection: { development_origins: number[] }
		holdout: HoldoutRow[]
		comparisons: {
			method: string
			test_months: number
			concordance: number | null
			event_only_mae_months: number | null
		}[]
	}>("/timing/summary")
	const names: Record<string, string> = {
		constant_hazard: "Overall historical change rate",
		class_hazard: "Historical rate by interpretation",
		boosted_hazard: "Calibrated timing model",
		logistic_hazard: "Calibrated timing model",
	}
	return (
		<>
			<h1>How well do we predict the next change?</h1>
			<p className="lead">
				First the research results on all genes, then the model running in this app, which covers three genes.
			</p>
			<PaperResults />
			<h2 className="app-results">This app's model: BRCA1, BRCA2 and TP53</h2>
			<p>
				A separate, smaller test of the forecasts shown in this app. Its numbers are not comparable with the
				all-gene results above. The model predicts time until the first future change, using earlier archive history. Cases whose
				follow-up ends without a change are kept as unknown event times, not labelled “never changes”.
			</p>
			{r.loading ? (
				<Loading />
			) : r.error ? (
				<Message error retry={r.retry}>
					{r.error}
				</Message>
			) : !r.data?.ready ? (
				<Message>Timing evaluation is not available yet.</Message>
			) : (
				<>
					<p className="scope-notice" role="note">
						Three genes · May–October 2026. This report is independent of the data snapshot selected elsewhere.
					</p>
					<h2>Later-month tests</h2>
					<p className="subtle">
						Model choice used earlier development months only. These results use six later starting months,
						May–October 2026; later months have shorter follow-up. Each model learns only from data already
						available at its starting month.
					</p>
					<div
						className="table-wrap"
						role="region"
						aria-label="Results table; scroll horizontally for more columns"
						tabIndex={0}
					>
						<p className="table-hint">Scroll horizontally to see all columns.</p>
						<table>
							<thead>
								<tr>
									<th>Method</th>
									<th>Which variant changes sooner?</th>
									<th>Average error in estimated wait</th>
								</tr>
							</thead>
							<tbody>
								{r.data.comparisons.map((row) => (
									<tr key={row.method}>
										<td>{names[row.method] || row.method}</td>
										<td>{percent(row.concordance)} of comparable pairs ordered correctly</td>
										<td>{row.event_only_mae_months?.toFixed(2)} months, among observed changes</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
					<TimingResults
						holdout={r.data.holdout || []}
						selected={r.data.selected}
						development={r.data.selection?.development_origins || []}
					/>
					<h2 className="timing-findings">What improved, and what did not?</h2>
					<p>
						The model is better at ordering variants by how soon they change. Its estimate of the actual
						waiting time has improved very little. We should not present this as reliable prediction of an
						exact future month.
					</p>
					<p className="subtle">
						The timing-error figure covers changes that we actually observed; it excludes unknown event
						times. Later test months have shorter follow-up. The detailed report also checks probability
						error at each observable horizon, follow-up coverage and censoring assumptions.
					</p>
					<details className="details">
						<summary>What the timing model does</summary>
						<p>
							A discrete-time model estimates the chance of the first change in each future month,
							conditional on no earlier change. It uses current interpretation, review and submission
							counts, previous changes, arrivals, evaluation ages and disagreement proportions.
							Probability calibration uses held-back earlier months; future test outcomes are not used for
							calibration.
						</p>
						<p>
							Most variants have a low six-month chance of changing. When that chance stays below 50%, the
							model cannot support a median change month. The conditional waiting time shown on
							Predictions assumes a change occurs within six months and is not a promise that one will
							occur.
						</p>
					</details>
				</>
			)}
			<details className="details">
				<summary>Earlier fixed-window experiments</summary>
				<p>
					The older experiments predicted whether the interpretation differed after one or three months. They
					did not predict the time of the next change and are retained separately for reproducibility.
				</p>
				<Link className="text-action" to="/earlier-checks.html">
					Earlier experiment: results
				</Link>{" "}
				·{" "}
				<Link className="text-action" to="/earlier-predictions.html">
					Earlier experiment: predicted variants
				</Link>
			</details>
		</>
	)
}

function ReleasesPage() {
	const { releases, refresh } = useRelease()
	const h = useResource<Health>("/health")
	return (
		<>
			<h1>Release archive</h1>
			<p className="lead">Every accepted snapshot remains available after the next import.</p>
			<div className="main-row">
				<section className="gene-list-col">
					{releases.length ? (
						releases.map((r) => (
							<details className="details" key={r.release_id}>
								<summary>
									{r.label}{" "}
									<span className="subtle">
										{fmt(r.stats.variants)} variants · {fmt(r.stats.assertions)} assertions
									</span>
								</summary>
								<p className="subtle">
									{r.provenance === "synthetic_fixture" ? "Synthetic fixture" : "ClinVar archive"}
									<br />
									Official agreement:{" "}
									{r.stats.variants ? percent(r.stats.matched / r.stats.variants) : "—"}
									<br />
									Reconstructed mismatches: {fmt(r.stats.mismatched)}
									<br />
									Manifest SHA-256: <code>{r.manifest_sha256}</code>
									<br />
									Accepted {new Date(r.imported_at).toLocaleString()}
								</p>
								<Link className="text-action" to={`/?release=${r.release_id}`}>
									Explore this release
								</Link>
							</details>
						))
					) : (
						<Message>
							No complete release published yet. The configured genes remain available on Explore.
						</Message>
					)}
					<p className="note">
						Only complete, chronologically ordered imports are published. Retrying an identical manifest
						leaves history unchanged.
					</p>
				</section>
				<aside className="side-col">
					<section>
						<h2>Local services</h2>
						{h.loading ? (
							<Loading />
						) : h.error ? (
							<Message error retry={h.retry}>
								{h.error}
							</Message>
						) : (
							<>
								{(["postgres", "mongodb", "neo4j"] as const).map((k) => (
									<div className="status-row" key={k}>
										<span>{{ postgres: "PostgreSQL", mongodb: "MongoDB", neo4j: "Neo4j" }[k]}</span>
										<span className={h.data?.[k].status === "ready" ? "status-ready" : "error"}>
											{h.data?.[k].status || "unavailable"}
										</span>
									</div>
								))}
								<dl className="facts">
									<Fact name="MongoDB pending events" value={h.data?.outbox?.mongo_pending ?? "—"} />
									<Fact name="Neo4j pending events" value={h.data?.outbox?.neo4j_pending ?? "—"} />
								</dl>
							</>
						)}
					</section>
					<button
						className="text-action"
						onClick={() => {
							refresh()
							h.retry()
						}}
					>
						Refresh release status
					</button>
				</aside>
			</div>
		</>
	)
}
function Moved({ to }: { to: string }) {
	const { search } = useLocation()
	return <Navigate replace to={to + search} />
}
export default function App() {
	return (
		<Routes>
			<Route element={<Layout />}>
				<Route path="/" element={<Home />} />
				<Route path="/gene.html" element={<ScopedGenePage />} />
				<Route path="/variant.html" element={<VariantPage />} />
				<Route path="/review-queue.html" element={<TimingPage />} />
				<Route path="/model-checks.html" element={<TimingChecksPage />} />
				<Route path="/earlier-predictions.html" element={<AuditPage />} />
				<Route path="/earlier-checks.html" element={<BenchmarkPage />} />
				<Route path="/audit.html" element={<Moved to="/review-queue.html" />} />
				<Route path="/benchmark.html" element={<Moved to="/model-checks.html" />} />
				<Route path="/endpoint-predictions.html" element={<Moved to="/earlier-predictions.html" />} />
				<Route path="/endpoint-checks.html" element={<Moved to="/earlier-checks.html" />} />
				<Route path="/releases.html" element={<ReleasesPage />} />
				<Route
					path="*"
					element={
						<Message>
							Page not found. <Link to="/">Return to genes</Link>
						</Message>
					}
				/>
			</Route>
		</Routes>
	)
}
