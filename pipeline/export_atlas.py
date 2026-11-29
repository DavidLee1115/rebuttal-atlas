#!/usr/bin/env python3
"""Aggregate RebuttalAtlas corpus + OpenAI Batch analyses into compact static JSON files for the web app."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CORPUS_PATH = ROOT / "data" / "corpus.jsonl"
ANALYSIS_DIR = ROOT / "data" / "cache" / "analysis"
EXPORT_DIR = ROOT / "web" / "public" / "data"

CONCERN_LABELS_ZH = {
    "missing_experiments_or_ablations": "缺少消融或關鍵實驗",
    "weak_or_missing_baselines": "基線模型偏弱或缺失",
    "limited_novelty_or_incremental": "創新性受質疑／偏漸進式",
    "theoretical_or_methodological_flaw": "理論證明或方法設計漏洞",
    "clarity_writing_or_presentation": "寫作清晰度與表達結構問題",
    "scalability_or_compute_overhead": "擴展性或算力開銷過高",
    "generalization_or_dataset_scope": "資料集覆蓋或泛化能力不足",
    "reproducibility_or_hyperparameters": "可重現性或超參數敏感",
    "overclaiming_or_unsupported_claims": "宣稱過度／證據不足",
    "ethics_safety_or_limitations": "倫理安全或限制揭露不足",
}

STRATEGY_LABELS_ZH = {
    "added_targeted_ablation": "補做針對性消融實驗",
    "added_new_baseline_comparison": "補齊強基線對比實驗",
    "added_new_dataset_or_scale_eval": "擴增資料集或大尺度驗證",
    "strengthened_theoretical_proof_or_analysis": "強化理論推導與嚴謹分析",
    "clarified_novelty_and_positioning": "釐清核心貢獻與文獻定位",
    "rewrote_and_improved_clarity": "重寫結構並修正敘述模糊處",
    "moderated_claims_and_added_limitations": "適度收斂主張並坦誠侷限",
    "addressed_compute_or_efficiency_concern": "補充效率與算力開銷實測",
    "insufficient_or_evasive_response": "回應避重就輕或未補關鍵證據",
    "none_visible": "未見顯著返修槓桿",
}


def main() -> None:
    if not CORPUS_PATH.exists():
        raise SystemExit(f"Missing {CORPUS_PATH}")

    corpus: dict[str, dict[str, Any]] = {}
    with CORPUS_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            corpus[row["paper_id"]] = row

    papers_out: list[dict[str, Any]] = []
    domain_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "accepted": 0, "rejected": 0, "borderline_accepted": 0, "borderline_total": 0, "score_sum": 0.0, "score_cnt": 0}
    )
    concern_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "fatal": 0, "accepted": 0, "rejected": 0, "examples": []}
    )
    strategy_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "accepted": 0, "rejected": 0, "borderline_accepted": 0, "borderline_total": 0}
    )
    archetype_counts: Counter[str] = Counter()
    score_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "accepted": 0})

    for analysis_path in sorted(ANALYSIS_DIR.glob("*.json")):
        pid = analysis_path.stem
        base = corpus.get(pid)
        if not base:
            continue
        ai = json.loads(analysis_path.read_text(encoding="utf-8"))

        accepted = base.get("accepted")
        is_bl = bool(base.get("is_borderline"))
        domain = ai.get("research_domain", "Other ML")
        arch = ai.get("outcome_archetype", "withdrawn_or_unknown")
        archetype_counts[arch] += 1

        ds = domain_stats[domain]
        ds["total"] += 1
        if accepted is True:
            ds["accepted"] += 1
        elif accepted is False:
            ds["rejected"] += 1
        if is_bl:
            ds["borderline_total"] += 1
            if accepted is True:
                ds["borderline_accepted"] += 1
        if isinstance(base.get("avg_score"), (int, float)):
            ds["score_sum"] += float(base["avg_score"])
            ds["score_cnt"] += 1
            bkey = f"{round(float(base['avg_score']) * 2) / 2:.1f}"
            score_buckets[bkey]["total"] += 1
            if accepted is True:
                score_buckets[bkey]["accepted"] += 1

        seen_tags: set[str] = set()
        for c in ai.get("primary_concerns", []):
            tag = c.get("tag")
            if not tag or tag in seen_tags:
                continue
            seen_tags.add(tag)
            cs = concern_stats[tag]
            cs["total"] += 1
            if c.get("severity") == "fatal" or ai.get("fatal_flaw_tag") == tag:
                cs["fatal"] += 1
            if accepted is True:
                cs["accepted"] += 1
            elif accepted is False:
                cs["rejected"] += 1
            if len(cs["examples"]) < 6 and c.get("evidence_quote"):
                cs["examples"].append(
                    {
                        "paper_id": pid,
                        "title": base["title"],
                        "accepted": accepted,
                        "avg_score": base.get("avg_score"),
                        "summary_zh": c.get("summary_zh", ""),
                        "quote": c.get("evidence_quote", ""),
                    }
                )

        for strat in set(ai.get("rebuttal_or_revision_levers", [])):
            ss = strategy_stats[strat]
            ss["total"] += 1
            if accepted is True:
                ss["accepted"] += 1
            elif accepted is False:
                ss["rejected"] += 1
            if is_bl:
                ss["borderline_total"] += 1
                if accepted is True:
                    ss["borderline_accepted"] += 1

        papers_out.append(
            {
                "id": pid,
                "venue": base["venue"],
                "year": base["year"],
                "title": base["title"],
                "decision": base["decision_raw"] or base["decision_tier"],
                "decision_tier": base["decision_tier"],
                "accepted": accepted,
                "scores": base.get("scores", []),
                "avg_score": base.get("avg_score"),
                "score_spread": base.get("score_spread"),
                "is_borderline": is_bl,
                "domain": domain,
                "archetype": arch,
                "consensus": ai.get("reviewer_consensus"),
                "fatal_flaw": ai.get("fatal_flaw_tag"),
                "concerns": ai.get("primary_concerns", []),
                "levers": ai.get("rebuttal_or_revision_levers", []),
                "verdict_zh": ai.get("verdict_reason_zh", ""),
                "verdict_en": ai.get("verdict_reason_en", ""),
                "tip_zh": ai.get("rebuttal_playbook_tip_zh", ""),
                "tip_en": ai.get("rebuttal_playbook_tip_en", ""),
                "quote": ai.get("standout_quote_en", ""),
                "severity": ai.get("severity_score", 5),
                "openreview_url": f"https://openreview.net/forum?id={pid}",
            }
        )

    papers_out.sort(
        key=lambda p: (
            0 if (p["is_borderline"] and p["accepted"] is True) else (1 if p["is_borderline"] else 2),
            -(p["score_spread"] or 0.0),
            p["id"],
        )
    )

    domains_list = []
    for name, d in sorted(domain_stats.items(), key=lambda kv: -kv[1]["total"]):
        decided = d["accepted"] + d["rejected"]
        domains_list.append(
            {
                "domain": name,
                "total": d["total"],
                "accepted": d["accepted"],
                "rejected": d["rejected"],
                "accept_rate": round(d["accepted"] / decided * 100, 1) if decided else 0.0,
                "borderline_total": d["borderline_total"],
                "borderline_accept_rate": round(d["borderline_accepted"] / d["borderline_total"] * 100, 1)
                if d["borderline_total"]
                else 0.0,
                "avg_score": round(d["score_sum"] / d["score_cnt"], 2) if d["score_cnt"] else None,
            }
        )

    concerns_list = []
    for tag, c in sorted(concern_stats.items(), key=lambda kv: -kv[1]["total"]):
        decided = c["accepted"] + c["rejected"]
        concerns_list.append(
            {
                "tag": tag,
                "label_zh": CONCERN_LABELS_ZH.get(tag, tag),
                "total": c["total"],
                "fatal_count": c["fatal"],
                "accepted": c["accepted"],
                "rejected": c["rejected"],
                "survival_rate": round(c["accepted"] / decided * 100, 1) if decided else 0.0,
                "examples": c["examples"],
            }
        )

    strategies_list = []
    for tag, s in sorted(strategy_stats.items(), key=lambda kv: -kv[1]["total"]):
        decided = s["accepted"] + s["rejected"]
        strategies_list.append(
            {
                "tag": tag,
                "label_zh": STRATEGY_LABELS_ZH.get(tag, tag),
                "total": s["total"],
                "accepted": s["accepted"],
                "rejected": s["rejected"],
                "accept_rate": round(s["accepted"] / decided * 100, 1) if decided else 0.0,
                "borderline_total": s["borderline_total"],
                "borderline_accept_rate": round(s["borderline_accepted"] / s["borderline_total"] * 100, 1)
                if s["borderline_total"]
                else 0.0,
            }
        )

    score_curve = [
        {
            "bucket": k,
            "total": v["total"],
            "accepted": v["accepted"],
            "accept_rate": round(v["accepted"] / v["total"] * 100, 1) if v["total"] else 0.0,
        }
        for k, v in sorted(score_buckets.items(), key=lambda kv: float(kv[0]))
        if v["total"] >= 3
    ]

    total_n = len(papers_out)
    acc_n = sum(1 for p in papers_out if p["accepted"] is True)
    rej_n = sum(1 for p in papers_out if p["accepted"] is False)
    bl_n = sum(1 for p in papers_out if p["is_borderline"])
    bl_acc = sum(1 for p in papers_out if p["is_borderline"] and p["accepted"] is True)

    overview = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stats": {
            "total_papers": total_n,
            "accepted": acc_n,
            "rejected": rej_n,
            "accept_rate": round(acc_n / (acc_n + rej_n) * 100, 1) if (acc_n + rej_n) else 0.0,
            "borderline_papers": bl_n,
            "borderline_accepted": bl_acc,
            "borderline_accept_rate": round(bl_acc / bl_n * 100, 1) if bl_n else 0.0,
        },
        "archetypes": dict(archetype_counts),
        "domains": domains_list,
        "concerns": concerns_list,
        "strategies": strategies_list,
        "score_curve": score_curve,
    }

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    (EXPORT_DIR / "overview.json").write_text(json.dumps(overview, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (EXPORT_DIR / "papers.json").write_text(
        json.dumps(papers_out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"[export] Exported {total_n} analyzed papers + aggregations -> {EXPORT_DIR}", flush=True)


if __name__ == "__main__":
    main()
