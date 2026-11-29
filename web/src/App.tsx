import React, { useEffect, useMemo, useState } from "react";
import * as OpenCC from "opencc-js";
import type { AtlasOverview, AtlasSlice, LangMode, PaperRecord } from "./types";

const t2s = OpenCC.Converter({ from: "tw", to: "cn" });

const CONCERN_LABELS_EN: Record<string, string> = {
  missing_experiments_or_ablations: "Missing Experiments / Ablations",
  weak_or_missing_baselines: "Weak or Missing Baselines",
  limited_novelty_or_incremental: "Limited Novelty / Incremental",
  theoretical_or_methodological_flaw: "Theoretical / Methodological Flaw",
  clarity_writing_or_presentation: "Clarity & Presentation",
  scalability_or_compute_overhead: "Scalability / Compute Overhead",
  generalization_or_dataset_scope: "Generalization / Dataset Scope",
  reproducibility_or_hyperparameters: "Reproducibility / Hyperparameters",
  overclaiming_or_unsupported_claims: "Overclaiming / Unsupported Claims",
  ethics_safety_or_limitations: "Ethics / Safety / Limitations",
};

const STRATEGY_LABELS_EN: Record<string, string> = {
  added_targeted_ablation: "Targeted Ablation Studies",
  added_new_baseline_comparison: "Strong Baseline Comparisons",
  added_new_dataset_or_scale_eval: "Expanded Datasets / Scaling Eval",
  strengthened_theoretical_proof_or_analysis: "Strengthened Proofs & Theory",
  clarified_novelty_and_positioning: "Clarified Novelty & Positioning",
  rewrote_and_improved_clarity: "Rewrote & Improved Clarity",
  moderated_claims_and_added_limitations: "Moderated Claims & Limitations",
  addressed_compute_or_efficiency_concern: "Efficiency & Compute Profiling",
  insufficient_or_evasive_response: "Insufficient / Evasive Response",
  none_visible: "No Clear Revision Lever",
};

type TabId = "overview" | "calculator" | "yoy" | "concerns" | "playbook" | "explorer";
type YearScope = "ALL" | "2025" | "2024";

export default function App() {
  const [lang, setLang] = useState<LangMode>("zh-Hant");
  const [yearScope, setYearScope] = useState<YearScope>("ALL");
  const [tab, setTab] = useState<TabId>("overview");
  const [overview, setOverview] = useState<AtlasOverview | null>(null);
  const [papersByYear, setPapersByYear] = useState<Record<string, PaperRecord[]>>({});
  const [loadingYear, setLoadingYear] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Interactive Survival Calculator state
  const [calcScores, setCalcScores] = useState("5, 5, 6, 6");
  const [calcDomain, setCalcDomain] = useState("LLM & Alignment");
  const [calcConcern, setCalcConcern] = useState("weak_or_missing_baselines");

  // Explorer filters
  const [query, setQuery] = useState("");
  const [domainFilter, setDomainFilter] = useState("ALL");
  const [concernFilter, setConcernFilter] = useState("ALL");
  const [outcomeFilter, setOutcomeFilter] = useState<"ALL" | "ACCEPT" | "REJECT" | "BORDERLINE">("ALL");
  const [page, setPage] = useState(1);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const tx = (zhHant: string, en: string) => {
    if (lang === "en") return en;
    if (lang === "zh-Hans") return t2s(zhHant);
    return zhHant;
  };
  const zhOnly = (zhHant: string) => (lang === "zh-Hans" ? t2s(zhHant) : zhHant);

  useEffect(() => {
    const base = (import.meta.env.BASE_URL || "./").replace(/\/+$/, "");
    fetch(`${base}/data/overview.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((ov) => {
        setOverview(ov as AtlasOverview);
        setLoading(false);
      })
      .catch((err: unknown) => {
        setError(String(err));
        setLoading(false);
      });
  }, []);

  // Load paper shards lazily when Explorer tab is opened or yearScope changes
  useEffect(() => {
    if (tab !== "explorer" || !overview) return;
    const base = (import.meta.env.BASE_URL || "./").replace(/\/+$/, "");
    const available = (overview.years || [2024]).map(String);
    const needed = yearScope === "ALL" ? available : available.filter((y) => y === yearScope);
    const missing = needed.filter((y) => !papersByYear[y]);
    if (missing.length === 0) return;

    let cancelled = false;
    (async () => {
      for (const yr of missing) {
        if (cancelled) return;
        setLoadingYear(yr);
        try {
          const res = await fetch(`${base}/data/papers_${yr}.json`);
          if (!res.ok) continue;
          const rows = (await res.json()) as PaperRecord[];
          if (!cancelled) {
            setPapersByYear((prev) => ({ ...prev, [yr]: rows }));
          }
        } catch {
          // ignore
        }
      }
      if (!cancelled) setLoadingYear(null);
    })();
    return () => {
      cancelled = true;
    };
  }, [tab, yearScope, overview, papersByYear]);

  const activeSlice: AtlasSlice | null = useMemo(() => {
    if (!overview) return null;
    if (yearScope !== "ALL" && overview.by_year?.[yearScope]) {
      return overview.by_year[yearScope];
    }
    return overview;
  }, [overview, yearScope]);

  const activePapers: PaperRecord[] = useMemo(() => {
    if (yearScope === "2025") return papersByYear["2025"] || [];
    if (yearScope === "2024") return papersByYear["2024"] || [];
    return [...(papersByYear["2025"] || []), ...(papersByYear["2024"] || [])];
  }, [papersByYear, yearScope]);

  const filteredPapers = useMemo(() => {
    const q = query.trim().toLowerCase();
    return activePapers.filter((p) => {
      if (domainFilter !== "ALL" && p.domain !== domainFilter) return false;
      if (concernFilter !== "ALL" && !p.concerns.some((c) => c.tag === concernFilter)) return false;
      if (outcomeFilter === "ACCEPT" && p.accepted !== true) return false;
      if (outcomeFilter === "REJECT" && p.accepted !== false) return false;
      if (outcomeFilter === "BORDERLINE" && !p.is_borderline) return false;
      if (q) {
        const hay = `${p.title} ${p.domain} ${p.verdict_zh} ${p.verdict_en} ${p.tip_zh} ${p.tip_en} ${p.quote}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [activePapers, query, domainFilter, concernFilter, outcomeFilter]);

  useEffect(() => {
    setPage(1);
  }, [query, domainFilter, concernFilter, outcomeFilter, yearScope]);

  const pageSize = 20;
  const totalPages = Math.max(1, Math.ceil(filteredPapers.length / pageSize));
  const pagedPapers = filteredPapers.slice((page - 1) * pageSize, page * pageSize);

  if (loading) {
    return (
      <div className="page">
        <p>{tx("正在載入頂會審稿與翻盤圖譜…", "Loading peer-review & turnaround atlas…")}</p>
      </div>
    );
  }

  if (error || !overview || !activeSlice) {
    return (
      <div className="page">
        <h1>RebuttalAtlas</h1>
        <p>{tx("尚未匯出靜態資料，請先執行 export_atlas.py。", "Static dataset not found. Run export_atlas.py first.")}</p>
        <pre>{error}</pre>
      </div>
    );
  }

  const { stats } = activeSlice;
  const hasYoY = Boolean(overview.by_year?.["2024"] && overview.by_year?.["2025"]);
  const y24 = overview.by_year?.["2024"];
  const y25 = overview.by_year?.["2025"];

  const lookupScoreRate = (avg: number, slice: AtlasSlice): number => {
    const rounded = (Math.round(avg * 2) / 2).toFixed(1);
    const exact = slice.score_curve.find((b) => b.bucket === rounded);
    if (exact) return exact.accept_rate;
    if (avg <= 3.0) return 0.0;
    if (avg >= 8.0) return 98.0;
    return slice.stats.accept_rate;
  };

  const parsedCalcScores = calcScores
    .split(/[\s,，;]+/)
    .map((s) => Number(s.trim()))
    .filter((n) => Number.isFinite(n) && n >= 1 && n <= 10);
  const calcAvg = parsedCalcScores.length > 0 ? parsedCalcScores.reduce((a, b) => a + b, 0) / parsedCalcScores.length : 5.5;
  const calcAvgPlus1 = parsedCalcScores.length > 0 ? (parsedCalcScores.reduce((a, b) => a + b, 0) + 1) / parsedCalcScores.length : 5.75;
  const calcAvgPlus2 = parsedCalcScores.length > 0 ? (parsedCalcScores.reduce((a, b) => a + b, 0) + 2) / parsedCalcScores.length : 6.0;

  return (
    <div className="page">
      <nav className="eco-bar" aria-label="Open Data Series">
        <span style={{ fontWeight: 700, fontFamily: "var(--font-mono)", fontSize: 11.5 }}>
          OPEN DATA SERIES
        </span>
        <div className="eco-links">
          <a href="https://davidlee1115.github.io/rebuttal-atlas/" className="current">RebuttalAtlas (18.5k ICLR)</a>
          <a href="https://davidlee1115.github.io/price-radar/">PriceRadar (231 SaaS)</a>
          <a href="https://davidlee1115.github.io/privacy-radar/">PrivacyRadar (216 Audits)</a>
          <a href="https://github.com/DavidLee1115/indie-atlas" target="_blank" rel="noreferrer">Indie Atlas (3.8k)</a>
        </div>
      </nav>

      <header className="masthead">
        <div>
          <div className="kicker">
            OPENREVIEW EMPIRICAL PEER-REVIEW ARCHIVE · {hasYoY ? "ICLR 2024 + 2025 FULL LONGITUDINAL EDITION" : "ICLR 2024 FULL EDITION"}
          </div>
          <h1>{tx("返修翻盤圖譜 · RebuttalAtlas", "RebuttalAtlas · Peer-Review Turnaround Archive")}</h1>
          <p className="subtitle">
            {tx(
              "基於 ICLR 2024 與 ICLR 2025 雙屆全會公開評審、Area Chair Metareview 與最終錄取結果的大規模結構化實證庫：橫向拆解致命批評、邊緣分數懸崖、跨年度內捲趨勢與可複用 Rebuttal 行動清單。",
              "Full-conference longitudinal empirical dissection of ICLR 2024 & 2025 peer reviews, Area Chair metareviews, and final decisions: fatal flaws, score cliffs, YoY shifts, and actionable rebuttal playbooks."
            )}
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          {hasYoY && (
            <div className="lang-switch" role="group" aria-label="Conference year">
              <button className={yearScope === "ALL" ? "active" : ""} onClick={() => setYearScope("ALL")}>
                2024+2025
              </button>
              <button className={yearScope === "2025" ? "active" : ""} onClick={() => setYearScope("2025")}>
                ICLR 2025
              </button>
              <button className={yearScope === "2024" ? "active" : ""} onClick={() => setYearScope("2024")}>
                ICLR 2024
              </button>
            </div>
          )}
          <div className="lang-switch" role="group" aria-label="Language switch">
            <button className={lang === "zh-Hant" ? "active" : ""} onClick={() => setLang("zh-Hant")}>
              繁
            </button>
            <button className={lang === "zh-Hans" ? "active" : ""} onClick={() => setLang("zh-Hans")}>
              简
            </button>
            <button className={lang === "en" ? "active" : ""} onClick={() => setLang("en")}>
              EN
            </button>
          </div>
        </div>
      </header>

      <section className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">{tx("已拆解真實論文", "Analyzed Papers")}</div>
          <div className="kpi-value">{stats.total_papers.toLocaleString()}</div>
          <div className="kpi-sub">
            {yearScope === "ALL" && hasYoY
              ? `2024: ${y24!.stats.total_papers.toLocaleString()} · 2025: ${y25!.stats.total_papers.toLocaleString()}`
              : tx("全量附原文審稿引證", "Grounded in verbatim quotes")}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{tx("整體錄取率", "Overall Accept Rate")}</div>
          <div className="kpi-value accept">{stats.accept_rate}%</div>
          <div className="kpi-sub">
            {stats.accepted.toLocaleString()} {tx("錄取", "Accepted")} / {stats.rejected.toLocaleString()}{" "}
            {tx("拒稿", "Rejected")}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{tx("邊緣／高分歧論文", "Borderline / Contested")}</div>
          <div className="kpi-value amber">{stats.borderline_papers.toLocaleString()}</div>
          <div className="kpi-sub">{tx("均分 4.5–6.5 或極差 ≥ 2", "Avg 4.5–6.5 or spread ≥ 2")}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{tx("邊緣組錄取率", "Borderline Survival")}</div>
          <div className="kpi-value">{stats.borderline_accept_rate}%</div>
          <div className="kpi-sub">
            {stats.borderline_accepted.toLocaleString()} {tx("篇成功上岸", "survived to accept")}
          </div>
        </div>
      </section>

      <nav className="nav-tabs">
        <button className={tab === "overview" ? "active" : ""} onClick={() => setTab("overview")}>
          {tx("分數曲線與領域總覽", "Score Curve & Domains")}
        </button>
        <button className={tab === "calculator" ? "active" : ""} onClick={() => setTab("calculator")}>
          {tx("✦ 翻盤機率計算器", "✦ Survival Calculator")}
        </button>
        {hasYoY && (
          <button className={tab === "yoy" ? "active" : ""} onClick={() => setTab("yoy")}>
            {tx("2024 vs. 2025 跨年劇變", "2024 vs. 2025 YoY Shift")}
          </button>
        )}
        <button className={tab === "concerns" ? "active" : ""} onClick={() => setTab("concerns")}>
          {tx("十大致命雷區榜", "Fatal Flaws Ranking")}
        </button>
        <button className={tab === "playbook" ? "active" : ""} onClick={() => setTab("playbook")}>
          {tx("返修翻盤槓桿", "Turnaround Levers")}
        </button>
        <button className={tab === "explorer" ? "active" : ""} onClick={() => setTab("explorer")}>
          {tx(`實證案例庫 (${stats.total_papers.toLocaleString()})`, `Case Explorer (${stats.total_papers.toLocaleString()})`)}
        </button>
      </nav>

      {tab === "overview" && (
        <>
          <div className="section-card">
            <h2 className="section-title">{tx("評審均分 vs. 最終錄取率懸崖曲線", "Mean Reviewer Score vs. Acceptance Cliff")}</h2>
            <p className="section-desc">
              {tx(
                "觀察從 5.0 → 5.5 → 6.0 → 6.5 的錄取率躍升：每一分在邊緣區間的 Rebuttal 拉分都決定勝負。",
                "Observe the sharp acceptance cliff across borderline mean scores — where every point gained during rebuttal flips the outcome."
              )}
            </p>
            <div className="curve-wrap">
              {activeSlice.score_curve.map((b) => (
                <div key={b.bucket} className="curve-col">
                  <div className="curve-pct">{b.accept_rate}%</div>
                  <div className="curve-bar-track">
                    <div
                      className={`curve-bar-fill ${b.accept_rate < 20 ? "low" : b.accept_rate < 65 ? "mid" : ""}`}
                      style={{ height: `${Math.max(4, b.accept_rate)}%` }}
                    />
                  </div>
                  <div className="curve-label">{b.bucket}</div>
                  <div className="curve-count">n={b.total}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="section-card">
            <h2 className="section-title">{tx("研究子領域錄取與邊緣存活對照", "Acceptance & Borderline Survival by Domain")}</h2>
            <div className="table-wrap"><table className="data-table">
              <thead>
                <tr>
                  <th>{tx("研究領域", "Domain")}</th>
                  <th>{tx("論文數", "Papers")}</th>
                  <th>{tx("平均分", "Avg Score")}</th>
                  <th>{tx("整體錄取率", "Accept Rate")}</th>
                  <th>{tx("邊緣組存活率", "Borderline Survival")}</th>
                </tr>
              </thead>
              <tbody>
                {activeSlice.domains.map((d) => (
                  <tr key={d.domain}>
                    <td><strong>{d.domain}</strong></td>
                    <td>{d.total.toLocaleString()}</td>
                    <td>{d.avg_score ?? "—"}</td>
                    <td>
                      <span
                        className="bar-inline"
                        style={{ width: `${Math.max(6, d.accept_rate * 1.1)}px`, background: "var(--accept)" }}
                      />
                      {d.accept_rate}%
                    </td>
                    <td>{d.borderline_accept_rate}%</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          </div>
        </>
      )}

      {tab === "calculator" && (() => {
        const baseRate = lookupScoreRate(calcAvg, activeSlice);
        const plus1Rate = lookupScoreRate(calcAvgPlus1, activeSlice);
        const plus2Rate = lookupScoreRate(calcAvgPlus2, activeSlice);
        const domObj = activeSlice.domains.find((d) => d.domain === calcDomain);
        const conObj = activeSlice.concerns.find((c) => c.tag === calcConcern);
        return (
          <div className="section-card">
            <h2 className="section-title">
              {tx("ICLR 翻盤機率實證計算器（純前端離線運算）", "ICLR Rebuttal Survival Calculator (18,593 Real Papers)")}
            </h2>
            <p className="section-desc">
              {tx(
                "輸入你目前的評審分數、所屬子領域與最核心的負評類型，立即估算歷史上岸機率，並模擬在 Rebuttal 把一位評審拉高 1–2 分後的勝率躍升。",
                "Enter your current reviewer scores, domain, and main critique to benchmark your empirical acceptance odds and simulate raising one reviewer by +1 or +2 points during rebuttal."
              )}
            </p>
            <div className="calc-grid">
              <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                <strong>{tx("評審分數（以逗號或空格分隔，1–10）", "Reviewer Scores (comma or space separated, 1–10)")}</strong>
                <input
                  type="text"
                  value={calcScores}
                  onChange={(e) => setCalcScores(e.target.value)}
                  style={{ padding: "9px 12px", border: "1px solid var(--border-strong)", borderRadius: 6, fontSize: 14 }}
                />
              </label>
              <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                <strong>{tx("研究子領域", "Research Domain")}</strong>
                <select
                  value={calcDomain}
                  onChange={(e) => setCalcDomain(e.target.value)}
                  style={{ padding: "9px 12px", border: "1px solid var(--border-strong)", borderRadius: 6, fontSize: 14, background: "var(--paper)" }}
                >
                  {activeSlice.domains.map((d) => (
                    <option key={d.domain} value={d.domain}>{d.domain} ({d.accept_rate}%)</option>
                  ))}
                </select>
              </label>
              <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                <strong>{tx("最棘手的審稿批評類型", "Primary Reviewer Concern")}</strong>
                <select
                  value={calcConcern}
                  onChange={(e) => setCalcConcern(e.target.value)}
                  style={{ padding: "9px 12px", border: "1px solid var(--border-strong)", borderRadius: 6, fontSize: 14, background: "var(--paper)" }}
                >
                  {activeSlice.concerns.map((c) => (
                    <option key={c.tag} value={c.tag}>
                      {lang === "en" ? CONCERN_LABELS_EN[c.tag] || c.tag : zhOnly(c.label_zh)} ({c.survival_rate}%)
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="calc-result">
              <div className="kpi-grid" style={{ margin: "0 0 14px" }}>
                <div className="kpi-card">
                  <div className="kpi-label">{tx("目前均分 / 歷史錄取率", "Current Avg / Odds")}</div>
                  <div className="kpi-value amber">{baseRate}%</div>
                  <div className="kpi-sub">avg {calcAvg.toFixed(2)} ({parsedCalcScores.length} {tx("位評審", "reviewers")})</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">{tx("若拉高 1 位評審 +1 分", "If 1 Reviewer +1 Pt")}</div>
                  <div className="kpi-value">{plus1Rate}%</div>
                  <div className="kpi-sub">
                    avg {calcAvgPlus1.toFixed(2)} ({plus1Rate >= baseRate ? "+" : ""}{(plus1Rate - baseRate).toFixed(1)}pp)
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">{tx("若拉高 1 位評審 +2 分", "If 1 Reviewer +2 Pts")}</div>
                  <div className="kpi-value accept">{plus2Rate}%</div>
                  <div className="kpi-sub">
                    avg {calcAvgPlus2.toFixed(2)} ({plus2Rate >= baseRate ? "+" : ""}{(plus2Rate - baseRate).toFixed(1)}pp)
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">{tx("領域基準 vs. 該批評存活率", "Domain vs. Concern Rate")}</div>
                  <div className="kpi-value" style={{ fontSize: 22 }}>
                    {domObj?.accept_rate ?? "—"}% / {conObj?.survival_rate ?? "—"}%
                  </div>
                  <div className="kpi-sub">{calcDomain}</div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  setDomainFilter(calcDomain);
                  setConcernFilter(calcConcern);
                  setOutcomeFilter("ACCEPT");
                  setTab("explorer");
                }}
                style={{
                  padding: "10px 18px",
                  borderRadius: 7,
                  border: "none",
                  background: "var(--ink)",
                  color: "var(--bg)",
                  fontWeight: 700,
                  cursor: "pointer",
                  fontSize: 13.5,
                }}
              >
                {tx("一鍵查看同領域＋同負評「成功翻盤錄取」真實案例 →", "Inspect Matching Accepted Turnaround Cases →")}
              </button>
            </div>
          </div>
        );
      })()}

      {tab === "yoy" && hasYoY && y24 && y25 && (
        <>
          {overview.yoy_report && (
            <div className="section-card">
              <div className="kicker">2024 → 2025 EXECUTIVE SYNTHESIS · 18,593 PAPERS</div>
              <h2 className="section-title">
                {lang === "en" ? overview.yoy_report.headline_en : zhOnly(overview.yoy_report.headline_zh)}
              </h2>
              <div className="takeaway-grid">
                {overview.yoy_report.takeaways.map((tk, idx) => (
                  <div key={idx} className="takeaway-card">
                    <div className="takeaway-metric">{tk.metric}</div>
                    <div style={{ fontWeight: 700, marginBottom: 4 }}>
                      {lang === "en" ? tk.title_en : zhOnly(tk.title_zh)}
                    </div>
                    <div style={{ fontSize: 13, color: "var(--ink-muted)" }}>
                      {lang === "en" ? tk.body_en : zhOnly(tk.body_zh)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          <div className="section-card">
            <h2 className="section-title">{tx("ICLR 2024 → 2025 各子領域投稿爆發與錄取率變動", "ICLR 2024 → 2025 Domain Growth & Acceptance Shift")}</h2>
            <p className="section-desc">
              {tx(
                `總解析論文量一年內由 ${y24.stats.total_papers.toLocaleString()} 篇暴增至 ${y25.stats.total_papers.toLocaleString()} 篇（+${(((y25.stats.total_papers - y24.stats.total_papers) / y24.stats.total_papers) * 100).toFixed(1)}%），直觀對比各賽道紅利變化。`,
                `Analyzed papers surged from ${y24.stats.total_papers.toLocaleString()} (2024) to ${y25.stats.total_papers.toLocaleString()} (2025) (+${(((y25.stats.total_papers - y24.stats.total_papers) / y24.stats.total_papers) * 100).toFixed(1)}%).`
              )}
            </p>
            <div className="table-wrap"><table className="data-table">
              <thead>
                <tr>
                  <th>{tx("研究領域", "Domain")}</th>
                  <th>2024 {tx("篇數", "Papers")}</th>
                  <th>2025 {tx("篇數", "Papers")}</th>
                  <th>{tx("投稿增幅", "Growth")}</th>
                  <th>2024 {tx("錄取率", "Accept")}</th>
                  <th>2025 {tx("錄取率", "Accept")}</th>
                  <th>{tx("錄取率差", "Delta")}</th>
                </tr>
              </thead>
              <tbody>
                {y25.domains.map((d25) => {
                  const d24 = y24.domains.find((x) => x.domain === d25.domain);
                  const growth = d24 && d24.total > 0 ? (((d25.total - d24.total) / d24.total) * 100).toFixed(0) : "—";
                  const delta = d24 ? (d25.accept_rate - d24.accept_rate).toFixed(1) : "—";
                  const deltaNum = d24 ? d25.accept_rate - d24.accept_rate : 0;
                  return (
                    <tr key={d25.domain}>
                      <td><strong>{d25.domain}</strong></td>
                      <td>{d24 ? d24.total.toLocaleString() : "—"}</td>
                      <td>{d25.total.toLocaleString()}</td>
                      <td><span className="pill neutral">+{growth}%</span></td>
                      <td>{d24 ? `${d24.accept_rate}%` : "—"}</td>
                      <td>{d25.accept_rate}%</td>
                      <td>
                        <span className={`pill ${deltaNum >= 0 ? "accept" : "reject"}`}>
                          {deltaNum >= 0 ? `+${delta}pp` : `${delta}pp`}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table></div>
          </div>

          <div className="section-card">
            <h2 className="section-title">{tx("十大審稿批評致命度跨年比較（2024 vs. 2025）", "Fatal Concern Survival Rates: 2024 vs. 2025")}</h2>
            <div className="table-wrap"><table className="data-table">
              <thead>
                <tr>
                  <th>{tx("審稿批評類型", "Concern Type")}</th>
                  <th>2024 {tx("提及數", "Mentions")}</th>
                  <th>2025 {tx("提及數", "Mentions")}</th>
                  <th>2024 {tx("存活率", "Survival")}</th>
                  <th>2025 {tx("存活率", "Survival")}</th>
                </tr>
              </thead>
              <tbody>
                {y25.concerns.map((c25) => {
                  const c24 = y24.concerns.find((x) => x.tag === c25.tag);
                  return (
                    <tr key={c25.tag}>
                      <td><strong>{lang === "en" ? CONCERN_LABELS_EN[c25.tag] || c25.tag : zhOnly(c25.label_zh)}</strong></td>
                      <td>{c24 ? c24.total.toLocaleString() : "—"}</td>
                      <td>{c25.total.toLocaleString()}</td>
                      <td>{c24 ? `${c24.survival_rate}%` : "—"}</td>
                      <td><strong>{c25.survival_rate}%</strong></td>
                    </tr>
                  );
                })}
              </tbody>
            </table></div>
          </div>
        </>
      )}

      {tab === "concerns" && (
        <div className="concern-grid">
          {activeSlice.concerns.map((c) => (
            <div key={c.tag} className="concern-card">
              <div className="concern-header">
                <div className="concern-title">
                  {lang === "en" ? CONCERN_LABELS_EN[c.tag] || c.tag : zhOnly(c.label_zh)}
                </div>
                <span className={`pill ${c.survival_rate < 25 ? "reject" : "amber"}`}>
                  {tx("存活率", "Survival")} {c.survival_rate}%
                </span>
              </div>
              <div className="paper-meta">
                <span className="pill neutral">{tx("出現次數", "Mentions")}: {c.total.toLocaleString()}</span>
                <span className="pill reject">{tx("致命主因", "Fatal")}: {c.fatal_count.toLocaleString()}</span>
                <button
                  style={{ border: "none", background: "none", cursor: "pointer", fontSize: "12px", textDecoration: "underline" }}
                  onClick={() => {
                    setConcernFilter(c.tag);
                    setTab("explorer");
                  }}
                >
                  {tx("查看相關案例 →", "Explore cases →")}
                </button>
              </div>
              {c.examples.slice(0, 2).map((ex) => (
                <div key={ex.paper_id} className="quote-box">
                  <div>
                    <strong>{ex.title}</strong>{" "}
                    <span className={`pill ${ex.accepted ? "accept" : "reject"}`}>
                      {ex.accepted ? "Accept" : "Reject"} {ex.avg_score ? `(${ex.avg_score})` : ""}
                    </span>
                  </div>
                  <div style={{ marginTop: 4 }}>"{ex.quote}"</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {tab === "playbook" && (
        <div className="section-card">
          <h2 className="section-title">{tx("返修與 Rebuttal 槓桿實證排行", "Empirical Rebuttal & Revision Levers")}</h2>
          <p className="section-desc">
            {tx(
              "依邊緣論文錄取關聯與出現頻次排序，幫你在有限的 7 天 Rebuttal 視窗內把算力與時間花在最能翻盤的動作上。",
              "Ranked by volume and borderline survival correlation to help you prioritize the highest-leverage actions in a 7-day rebuttal window."
            )}
          </p>
          <table className="data-table">
            <thead>
              <tr>
                <th>{tx("返修槓桿策略", "Rebuttal / Revision Lever")}</th>
                <th>{tx("涉及論文數", "Papers")}</th>
                <th>{tx("整體錄取率", "Overall Accept")}</th>
                <th>{tx("邊緣組存活率", "Borderline Survival")}</th>
              </tr>
            </thead>
            <tbody>
              {activeSlice.strategies.map((s) => (
                <tr key={s.tag}>
                  <td><strong>{lang === "en" ? STRATEGY_LABELS_EN[s.tag] || s.tag : zhOnly(s.label_zh)}</strong></td>
                  <td>{s.total.toLocaleString()}</td>
                  <td>{s.accept_rate}%</td>
                  <td>
                    <span
                      className="bar-inline"
                      style={{
                        width: `${Math.max(6, s.borderline_accept_rate * 1.2)}px`,
                        background: s.borderline_accept_rate >= 30 ? "var(--accept)" : "var(--amber)",
                      }}
                    />
                    {s.borderline_accept_rate}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "explorer" && (
        <>
          <div className="filters-bar">
            <input
              type="search"
              placeholder={tx("搜尋論文標題、審稿引句、返修建議…", "Search title, reviewer quote, or rebuttal tip…")}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <select value={domainFilter} onChange={(e) => setDomainFilter(e.target.value)}>
              <option value="ALL">{tx("全部領域", "All Domains")}</option>
              {activeSlice.domains.map((d) => (
                <option key={d.domain} value={d.domain}>
                  {d.domain} ({d.total})
                </option>
              ))}
            </select>
            <select value={concernFilter} onChange={(e) => setConcernFilter(e.target.value)}>
              <option value="ALL">{tx("全部審稿批評", "All Concerns")}</option>
              {activeSlice.concerns.map((c) => (
                <option key={c.tag} value={c.tag}>
                  {lang === "en" ? CONCERN_LABELS_EN[c.tag] || c.tag : zhOnly(c.label_zh)} ({c.total})
                </option>
              ))}
            </select>
            <select
              value={outcomeFilter}
              onChange={(e) => setOutcomeFilter(e.target.value as "ALL" | "ACCEPT" | "REJECT" | "BORDERLINE")}
            >
              <option value="ALL">{tx("全部結果", "All Outcomes")}</option>
              <option value="BORDERLINE">{tx("只看邊緣／高分歧", "Borderline / Contested")}</option>
              <option value="ACCEPT">{tx("只看錄取", "Accepted Only")}</option>
              <option value="REJECT">{tx("只看拒稿", "Rejected Only")}</option>
            </select>
          </div>

          <div style={{ fontSize: 13, color: "var(--ink-muted)", marginBottom: 12 }}>
            {loadingYear
              ? tx(`正在載入 ICLR ${loadingYear} 案例分片…`, `Loading ICLR ${loadingYear} paper shard…`)
              : tx(`共篩選出 ${filteredPapers.length.toLocaleString()} 篇真實論文`, `${filteredPapers.length.toLocaleString()} papers matched`)}
          </div>

          {pagedPapers.map((p) => {
            const isOpen = expandedId === p.id;
            return (
              <article key={p.id} className="paper-card">
                <div className="paper-top">
                  <div>
                    <h3 className="paper-title">{p.title}</h3>
                    <div className="paper-meta">
                      <span className="pill neutral">ICLR {p.year}</span>
                      <span className={`pill ${p.accepted ? "accept" : "reject"}`}>{p.decision}</span>
                      <span className="pill neutral">{p.domain}</span>
                      {p.avg_score !== null && (
                        <span className="pill amber">
                          {tx("分數", "Scores")}: [{p.scores.join(", ")}] · avg {p.avg_score}
                        </span>
                      )}
                      <a href={p.openreview_url} target="_blank" rel="noreferrer" style={{ fontSize: 12.5 }}>
                        OpenReview ↗
                      </a>
                    </div>
                  </div>
                  <button
                    onClick={() => setExpandedId(isOpen ? null : p.id)}
                    style={{
                      padding: "6px 12px",
                      border: "1px solid var(--border-strong)",
                      borderRadius: 6,
                      background: "var(--bg)",
                      cursor: "pointer",
                      fontSize: 12.5,
                      fontWeight: 600,
                    }}
                  >
                    {isOpen ? tx("收合證據", "Hide Quotes") : tx("展開原文證據", "Inspect Quotes")}
                  </button>
                </div>

                <p className="paper-verdict">{lang === "en" ? p.verdict_en : zhOnly(p.verdict_zh)}</p>
                <div className="tip-banner">
                  <strong>{tx("可複用返修建議：", "Rebuttal Playbook Tip: ")}</strong>
                  {lang === "en" ? p.tip_en : zhOnly(p.tip_zh)}
                </div>

                {isOpen && (
                  <div style={{ marginTop: 12 }}>
                    {p.quote && (
                      <div className="quote-box">
                        <strong>{tx("決定性評審原句：", "Decisive Reviewer Quote: ")}</strong>"{p.quote}"
                      </div>
                    )}
                    {p.concerns.map((c, idx) => (
                      <div key={idx} className="quote-box">
                        <div>
                          <span className={`pill ${c.severity === "fatal" ? "reject" : "amber"}`}>{c.severity}</span>{" "}
                          <strong>{CONCERN_LABELS_EN[c.tag] || c.tag}</strong> — {zhOnly(c.summary_zh)}
                        </div>
                        <div style={{ marginTop: 4 }}>"{c.evidence_quote}"</div>
                      </div>
                    ))}
                  </div>
                )}
              </article>
            );
          })}

          <div className="pager">
            <button disabled={page <= 1} onClick={() => setPage((x) => Math.max(1, x - 1))}>
              ← {tx("上一頁", "Prev")}
            </button>
            <span>{page} / {totalPages}</span>
            <button disabled={page >= totalPages} onClick={() => setPage((x) => Math.min(totalPages, x + 1))}>
              {tx("下一頁", "Next")} →
            </button>
          </div>
        </>
      )}

      <footer className="footer-callout">
        <div>
          <strong>{tx("正準備撰寫 Major / Minor Revision 回覆信？", "Drafting a Response to Reviewers?")}</strong>{" "}
          {tx(
            "搭配本系列的 RebuttalDiff 審計工作台，自動比對原稿與修訂稿紅綠字詞差異、防漏答每個審稿子問題。",
            "Pair this archive with RebuttalDiff to audit word-level manuscript diffs and catch missed reviewer sub-questions."
          )}
        </div>
        <div style={{ fontFamily: "var(--font-mono)", fontSize: 12, color: "var(--ink-muted)" }}>
          Updated {overview.updated_at.slice(0, 10)} · Static Zero-Cost Archive
        </div>
      </footer>
    </div>
  );
}
