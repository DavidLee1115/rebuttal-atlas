import React, { useEffect, useMemo, useState } from "react";
import * as OpenCC from "opencc-js";
import type { AtlasOverview, LangMode, PaperRecord } from "./types";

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

type TabId = "overview" | "concerns" | "playbook" | "explorer";

export default function App() {
  const [lang, setLang] = useState<LangMode>("zh-Hant");
  const [tab, setTab] = useState<TabId>("overview");
  const [overview, setOverview] = useState<AtlasOverview | null>(null);
  const [papers, setPapers] = useState<PaperRecord[]>([]);
  const [papersLoading, setPapersLoading] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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
        return fetch(`${base}/data/papers.json`);
      })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((ps) => {
        setPapers(ps as PaperRecord[]);
        setPapersLoading(false);
      })
      .catch((err: unknown) => {
        setError(String(err));
        setLoading(false);
        setPapersLoading(false);
      });
  }, []);

  const filteredPapers = useMemo(() => {
    const q = query.trim().toLowerCase();
    return papers.filter((p) => {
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
  }, [papers, query, domainFilter, concernFilter, outcomeFilter]);

  useEffect(() => {
    setPage(1);
  }, [query, domainFilter, concernFilter, outcomeFilter]);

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

  if (error || !overview) {
    return (
      <div className="page">
        <h1>RebuttalAtlas</h1>
        <p>{tx("尚未匯出靜態資料，請先執行 export_atlas.py。", "Static dataset not found. Run export_atlas.py first.")}</p>
        <pre>{error}</pre>
      </div>
    );
  }

  const { stats } = overview;

  return (
    <div className="page">
      <header className="masthead">
        <div>
          <div className="kicker">OPENREVIEW EMPIRICAL PEER-REVIEW ARCHIVE · ICLR 2024 FULL EDITION</div>
          <h1>{tx("返修翻盤圖譜 · RebuttalAtlas", "RebuttalAtlas · Peer-Review Turnaround Archive")}</h1>
          <p className="subtitle">
            {tx(
              "基於 ICLR 公開評審與錄取結果的大規模結構化實證庫：拆解哪些審稿批評最致命、邊緣分數如何翻盤、各子領域錄取門檻與可直接複用的 Rebuttal 行動清單。",
              "Large-scale empirical dissection of public ICLR peer reviews and decisions: fatal flaws vs. survivable critiques, borderline turnaround levers, and verbatim reviewer evidence."
            )}
          </p>
        </div>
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
      </header>

      <section className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">{tx("已拆解真實論文", "Analyzed Papers")}</div>
          <div className="kpi-value">{stats.total_papers.toLocaleString()}</div>
          <div className="kpi-sub">{tx("全量附原文審稿引證", "Grounded in verbatim quotes")}</div>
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
        <button className={tab === "concerns" ? "active" : ""} onClick={() => setTab("concerns")}>
          {tx("十大致命雷區榜", "Fatal Flaws Ranking")}
        </button>
        <button className={tab === "playbook" ? "active" : ""} onClick={() => setTab("playbook")}>
          {tx("返修翻盤槓桿", "Turnaround Levers")}
        </button>
        <button className={tab === "explorer" ? "active" : ""} onClick={() => setTab("explorer")}>
          {papersLoading
            ? tx("實證案例庫 (載入中…)", "Case Explorer (Loading…)")
            : tx(`實證案例庫 (${papers.length.toLocaleString()})`, `Case Explorer (${papers.length.toLocaleString()})`)}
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
              {overview.score_curve.map((b) => (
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
            <table className="data-table">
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
                {overview.domains.map((d) => (
                  <tr key={d.domain}>
                    <td>
                      <strong>{d.domain}</strong>
                    </td>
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
            </table>
          </div>
        </>
      )}

      {tab === "concerns" && (
        <div className="concern-grid">
          {overview.concerns.map((c) => (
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
                <span className="pill neutral">
                  {tx("出現次數", "Mentions")}: {c.total.toLocaleString()}
                </span>
                <span className="pill reject">
                  {tx("致命主因", "Fatal")}: {c.fatal_count.toLocaleString()}
                </span>
                <button
                  style={{
                    border: "none",
                    background: "none",
                    cursor: "pointer",
                    fontSize: "12px",
                    textDecoration: "underline",
                  }}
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
              {overview.strategies.map((s) => (
                <tr key={s.tag}>
                  <td>
                    <strong>{lang === "en" ? STRATEGY_LABELS_EN[s.tag] || s.tag : zhOnly(s.label_zh)}</strong>
                  </td>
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
              {overview.domains.map((d) => (
                <option key={d.domain} value={d.domain}>
                  {d.domain} ({d.total})
                </option>
              ))}
            </select>
            <select value={concernFilter} onChange={(e) => setConcernFilter(e.target.value)}>
              <option value="ALL">{tx("全部審稿批評", "All Concerns")}</option>
              {overview.concerns.map((c) => (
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
            {tx(`共篩選出 ${filteredPapers.length.toLocaleString()} 篇真實論文`, `${filteredPapers.length.toLocaleString()} papers matched`)}
          </div>

          {pagedPapers.map((p) => {
            const isOpen = expandedId === p.id;
            return (
              <article key={p.id} className="paper-card">
                <div className="paper-top">
                  <div>
                    <h3 className="paper-title">{p.title}</h3>
                    <div className="paper-meta">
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
            <span>
              {page} / {totalPages}
            </span>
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
