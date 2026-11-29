export type LangMode = "zh-Hant" | "zh-Hans" | "en";

export interface ConcernItem {
  tag: string;
  severity: "fatal" | "major" | "minor";
  summary_zh: string;
  evidence_quote: string;
}

export interface PaperRecord {
  id: string;
  venue: string;
  year: number;
  title: string;
  decision: string;
  decision_tier: string;
  accepted: boolean | null;
  scores: number[];
  avg_score: number | null;
  score_spread: number | null;
  is_borderline: boolean;
  domain: string;
  archetype: string;
  consensus: string;
  fatal_flaw: string | null;
  concerns: ConcernItem[];
  levers: string[];
  verdict_zh: string;
  verdict_en: string;
  tip_zh: string;
  tip_en: string;
  quote: string;
  severity: number;
  openreview_url: string;
}

export interface DomainStat {
  domain: string;
  total: number;
  accepted: number;
  rejected: number;
  accept_rate: number;
  borderline_total: number;
  borderline_accept_rate: number;
  avg_score: number | null;
}

export interface ConcernStat {
  tag: string;
  label_zh: string;
  total: number;
  fatal_count: number;
  accepted: number;
  rejected: number;
  survival_rate: number;
  examples: {
    paper_id: string;
    title: string;
    accepted: boolean | null;
    avg_score: number | null;
    summary_zh: string;
    quote: string;
  }[];
}

export interface StrategyStat {
  tag: string;
  label_zh: string;
  total: number;
  accepted: number;
  rejected: number;
  accept_rate: number;
  borderline_total: number;
  borderline_accept_rate: number;
}

export interface ScoreBucket {
  bucket: string;
  total: number;
  accepted: number;
  accept_rate: number;
}

export interface AtlasSlice {
  stats: {
    total_papers: number;
    accepted: number;
    rejected: number;
    accept_rate: number;
    borderline_papers: number;
    borderline_accepted: number;
    borderline_accept_rate: number;
  };
  archetypes: Record<string, number>;
  domains: DomainStat[];
  concerns: ConcernStat[];
  strategies: StrategyStat[];
  score_curve: ScoreBucket[];
}

export interface YoYReport {
  headline_zh: string;
  headline_en: string;
  takeaways: Array<{
    metric: string;
    title_zh: string;
    title_en: string;
    body_zh: string;
    body_en: string;
  }>;
}

export interface AtlasOverview extends AtlasSlice {
  updated_at: string;
  years?: number[];
  by_year?: Record<string, AtlasSlice>;
  yoy_report?: YoYReport;
}
