#!/usr/bin/env python3
"""OpenAI 50%-off Batch API analyzer for RebuttalAtlas (OpenReview ICLR peer-review & turnaround analysis)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CORPUS_PATH = ROOT / "data" / "corpus.jsonl"
ANALYSIS_DIR = ROOT / "data" / "cache" / "analysis"
BATCH_DIR = ROOT / "data" / "batch"
USAGE_LOG = ROOT / "data" / "usage_log.json"
FALLBACK_ENV = ROOT.parent / "indie-atlas" / ".env"

MODEL_PRICING: dict[str, tuple[float, float]] = {
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6-luna": (0.10, 0.50),
    "gpt-5-mini": (0.25, 2.00),
    "gpt-4o-mini": (0.15, 0.60),
}

CONCERN_TAXONOMY = [
    "missing_experiments_or_ablations",
    "weak_or_missing_baselines",
    "limited_novelty_or_incremental",
    "theoretical_or_methodological_flaw",
    "clarity_writing_or_presentation",
    "scalability_or_compute_overhead",
    "generalization_or_dataset_scope",
    "reproducibility_or_hyperparameters",
    "overclaiming_or_unsupported_claims",
    "ethics_safety_or_limitations",
]

STRATEGY_TAXONOMY = [
    "added_targeted_ablation",
    "added_new_baseline_comparison",
    "added_new_dataset_or_scale_eval",
    "strengthened_theoretical_proof_or_analysis",
    "clarified_novelty_and_positioning",
    "rewrote_and_improved_clarity",
    "moderated_claims_and_added_limitations",
    "addressed_compute_or_efficiency_concern",
    "insufficient_or_evasive_response",
    "none_visible",
]

ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "research_domain",
        "outcome_archetype",
        "reviewer_consensus",
        "primary_concerns",
        "fatal_flaw_tag",
        "rebuttal_or_revision_levers",
        "verdict_reason_zh",
        "verdict_reason_en",
        "rebuttal_playbook_tip_zh",
        "rebuttal_playbook_tip_en",
        "standout_quote_en",
        "severity_score",
    ],
    "properties": {
        "research_domain": {
            "type": "string",
            "enum": [
                "LLM & Alignment",
                "Agents & Reasoning",
                "Multimodal & Vision",
                "Generative & Diffusion",
                "RL & Control",
                "Graph & Geometric ML",
                "Theory & Optimization",
                "Efficiency & Systems",
                "Trustworthy & Safety",
                "Science & Bio ML",
                "Other ML",
            ],
        },
        "outcome_archetype": {
            "type": "string",
            "enum": [
                "strong_accept",
                "borderline_accept",
                "contested_accept",
                "borderline_reject",
                "contested_reject",
                "clear_reject",
                "withdrawn_or_unknown",
            ],
        },
        "reviewer_consensus": {
            "type": "string",
            "enum": ["unanimous_positive", "mixed_leaning_accept", "polarized", "mixed_leaning_reject", "unanimous_negative"],
        },
        "primary_concerns": {
            "type": "array",
            "minItems": 1,
            "maxItems": 4,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["tag", "severity", "summary_zh", "evidence_quote"],
                "properties": {
                    "tag": {"type": "string", "enum": CONCERN_TAXONOMY},
                    "severity": {"type": "string", "enum": ["fatal", "major", "minor"]},
                    "summary_zh": {"type": "string"},
                    "evidence_quote": {"type": "string"},
                },
            },
        },
        "fatal_flaw_tag": {"type": ["string", "null"], "enum": CONCERN_TAXONOMY + [None]},
        "rebuttal_or_revision_levers": {
            "type": "array",
            "minItems": 1,
            "maxItems": 3,
            "items": {"type": "string", "enum": STRATEGY_TAXONOMY},
        },
        "verdict_reason_zh": {"type": "string"},
        "verdict_reason_en": {"type": "string"},
        "rebuttal_playbook_tip_zh": {"type": "string"},
        "rebuttal_playbook_tip_en": {"type": "string"},
        "standout_quote_en": {"type": "string"},
        "severity_score": {"type": "integer", "minimum": 1, "maximum": 10},
    },
}

SYSTEM_PROMPT = """你是一位頂尖機器學習會議（ICLR / NeurIPS / ICML）的資深 Area Chair（領域主席）與論文返修指導專家。
請根據提供的論文標題、摘要、評審分數、最終錄取結果與完整審稿意見，精準拆解這篇論文的「關鍵爭議點、勝負分水嶺與可複用 Rebuttal 策略」。

嚴格要求：
1. **忠實於審稿原文，絕不編造不存在的實驗或審稿意見**：每個 primary_concerns 必須附上不超過 160 字元的原文短句（evidence_quote）作為查證證據；standout_quote_en 摘錄最能決定錄取或拒稿命運的一句評審關鍵評語。
2. **中英雙語高品質輸出**：
   - verdict_reason_zh（繁體中文，2–3 句）與 verdict_reason_en（精練英文，2 句）：聚焦審稿意見中的核心共識、分歧焦點與關鍵證據缺口，簡潔剖析本篇最終錄取或被拒的決定因素（僅在審稿文內確有 post-rebuttal 紀錄時才引用，無需反覆聲明缺少作者回覆）。
   - rebuttal_playbook_tip_zh（繁體中文，1–2 句）與 rebuttal_playbook_tip_en（英文，1–2 句）：提煉給未來投稿者在 Rebuttal 階段最可執行的具體行動建議（例如應該補哪類消融、怎麼回應新穎性質疑或收斂主張）。
3. **精準分類**：
   - 若論文最終被拒或撤稿，fatal_flaw_tag 指出最致命的單一主因；若成功錄取且無致命傷，可填 null。
   - rebuttal_or_revision_levers 標記在審稿討論中實際奏效（或本可逆轉局勢）的返修槓桿。
   - severity_score（1–10）：評估審稿爭議的棘手程度（10 表示極難靠文字回覆解決的硬傷，1 表示輕微寫作/細節修改）。"""


def load_dotenv_chain() -> None:
    for path in (ROOT / ".env", FALLBACK_ENV):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            val = v.strip().strip("\"'")
            if val:
                os.environ.setdefault(k.strip(), val)


def estimate_tokens(text: str) -> int:
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    ascii_chars = len(text) - non_ascii
    return int(non_ascii * 1.1 + ascii_chars * 0.3)


def calc_cost(model: str, in_tok: int, out_tok: int) -> float:
    in_rate, out_rate = MODEL_PRICING.get(model, (1.00, 5.00))
    return (in_tok / 1_000_000) * in_rate + (out_tok / 1_000_000) * out_rate


def record_usage(kind: str, model: str, in_tok: int, out_tok: int, cost_usd: float) -> None:
    USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = json.loads(USAGE_LOG.read_text(encoding="utf-8")) if USAGE_LOG.exists() else {"total_usd": 0.0, "runs": []}
    log["runs"].append(
        {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "kind": kind,
            "model": model,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": round(cost_usd, 6),
        }
    )
    log["total_usd"] = round(sum(r["cost_usd"] for r in log["runs"]), 6)
    USAGE_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_user_prompt(paper: dict[str, Any]) -> str:
    payload = {
        "paper_id": paper["paper_id"],
        "venue": f"{paper['venue']} {paper['year']}",
        "title": paper["title"],
        "abstract": paper["abstract"][:1600],
        "decision": paper["decision_raw"] or paper["decision_tier"],
        "accepted": paper["accepted"],
        "scores": paper["scores"],
        "avg_score": paper["avg_score"],
        "score_spread": paper["score_spread"],
        "reviews": paper["reviews_digest"][:9500],
    }
    return json.dumps(payload, ensure_ascii=False)


def build_request_body(paper: dict[str, Any], model: str, reasoning: str = "none") -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "instructions": SYSTEM_PROMPT,
        "input": build_user_prompt(paper),
        "text": {
            "format": {
                "type": "json_schema",
                "name": "rebuttal_atlas_paper_analysis",
                "strict": True,
                "schema": ANALYSIS_SCHEMA,
            }
        },
        "max_output_tokens": 2200,
        "store": False,
    }
    if model.startswith(("gpt-6", "gpt-5")):
        body["reasoning"] = {"effort": reasoning}
    return body


def load_pending_papers(corpus_path: Path = CORPUS_PATH, limit: int = 0, force: bool = False) -> list[dict[str, Any]]:
    if not corpus_path.exists():
        raise SystemExit(f"Corpus not found at {corpus_path}.")
    selected: list[dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            p = json.loads(line)
            cache_p = ANALYSIS_DIR / f"{p['paper_id']}.json"
            if cache_p.exists() and not force:
                continue
            selected.append(p)
            if limit > 0 and len(selected) >= limit:
                break
    return selected


def _extract_output_text(body: dict[str, Any]) -> str | None:
    if isinstance(body.get("output_text"), str) and body["output_text"]:
        return body["output_text"]
    for item in body.get("output", []):
        for part in item.get("content", []):
            if part.get("type") == "output_text" and part.get("text"):
                return part["text"]
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze ICLR peer reviews via 50%%-off OpenAI Batch API")
    parser.add_argument("--model", default="gpt-6.1-terra")
    parser.add_argument("--reasoning", default="none", choices=["none", "low", "medium"])
    parser.add_argument("--mode", default="batch", choices=["batch", "sync"])
    parser.add_argument("--action", default="submit", choices=["submit", "status", "collect"])
    parser.add_argument("--batch-id", default="")
    parser.add_argument("--corpus", default=str(CORPUS_PATH))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--chunk-size", type=int, default=2500)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    load_dotenv_chain()

    if args.mode == "batch" and args.action == "status":
        from openai import OpenAI

        client = OpenAI()
        b = client.batches.retrieve(args.batch_id)
        print(json.dumps({"id": b.id, "status": b.status, "counts": b.request_counts.model_dump()}, indent=2))
        return

    if args.mode == "batch" and args.action == "collect":
        from openai import OpenAI

        BATCH_DIR.mkdir(parents=True, exist_ok=True)
        ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
        client = OpenAI()
        out_path = BATCH_DIR / f"{args.batch_id}.output.jsonl"
        meta_path = BATCH_DIR / f"{args.batch_id}.meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        if out_path.exists() and out_path.stat().st_size > 0:
            content = out_path.read_text(encoding="utf-8")
        else:
            b = client.batches.retrieve(args.batch_id)
            if b.status != "completed" or not b.output_file_id:
                raise SystemExit(f"Batch {args.batch_id} not completed (status={b.status})")
            print(f"[collect] Streaming output file {b.output_file_id} for {args.batch_id}...", flush=True)
            tmp_path = out_path.with_suffix(".tmp.jsonl")
            total_bytes = 0
            last_mb = 0
            with client.files.with_streaming_response.content(b.output_file_id) as resp:
                with tmp_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=262_144):
                        fh.write(chunk)
                        total_bytes += len(chunk)
                        mb = total_bytes // (2 * 1024 * 1024)
                        if mb > last_mb:
                            last_mb = mb
                            print(f"  downloaded {total_bytes / (1024 * 1024):.1f} MB...", flush=True)
            tmp_path.replace(out_path)
            print(f"[collect] Finished download ({total_bytes / (1024 * 1024):.2f} MB) -> {out_path.name}", flush=True)
            content = out_path.read_text(encoding="utf-8")

        model_used = meta.get("model", args.model)
        saved = 0
        failed = 0
        total_in = 0
        total_out = 0
        for line in content.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            pid = row.get("custom_id", "")
            body = (row.get("response") or {}).get("body") or {}
            usage = body.get("usage") or {}
            total_in += usage.get("input_tokens", 0)
            total_out += usage.get("output_tokens", 0)
            txt = _extract_output_text(body)
            if not txt:
                failed += 1
                continue
            try:
                data = json.loads(txt)
                data["paper_id"] = pid
                data["model_used"] = model_used
                data["analyzed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                (ANALYSIS_DIR / f"{pid}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                saved += 1
            except Exception:
                failed += 1

        cost = calc_cost(model_used, total_in, total_out) * 0.5
        record_usage("batch_analyze", model_used, total_in, total_out, cost)
        print(
            f"[collect] saved={saved} failed={failed} in={total_in:,} out={total_out:,} batch_cost=US${cost:.4f}",
            flush=True,
        )
        return

    papers = load_pending_papers(corpus_path=Path(args.corpus), limit=args.limit, force=args.force)
    if not papers:
        print("[analyze] No pending papers to analyze.")
        return

    if args.dry_run:
        sys_tok = estimate_tokens(SYSTEM_PROMPT) + 220
        total_in = sum(sys_tok + estimate_tokens(build_user_prompt(p)) for p in papers)
        total_out = len(papers) * 680
        sync_cost = calc_cost(args.model, total_in, total_out)
        print(f"=== RebuttalAtlas Dry Run ({args.model}, effort={args.reasoning}) ===")
        print(f"Papers to analyze   : {len(papers)}")
        print(f"Est. input tokens   : {total_in:,}")
        print(f"Est. output tokens  : {total_out:,}")
        print(f"Est. sync cost      : US${sync_cost:.4f}")
        print(f"Est. Batch API (50%): US${sync_cost * 0.5:.4f}")
        return

    from openai import OpenAI

    client = OpenAI()
    if args.mode == "sync":
        ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
        total_cost = 0.0
        for idx, p in enumerate(papers, 1):
            resp = client.responses.create(**build_request_body(p, args.model, args.reasoning))
            data = json.loads(resp.output_text)
            data["paper_id"] = p["paper_id"]
            data["model_used"] = args.model
            data["analyzed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            (ANALYSIS_DIR / f"{p['paper_id']}.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            in_tok = resp.usage.input_tokens if resp.usage else 0
            out_tok = resp.usage.output_tokens if resp.usage else 0
            c = calc_cost(args.model, in_tok, out_tok)
            total_cost += c
            record_usage("sync_analyze", args.model, in_tok, out_tok, c)
            print(
                f"  [{idx}/{len(papers)}] {p['paper_id']} ({p['decision_tier']}) -> "
                f"{data['research_domain']} | {data['outcome_archetype']} | US${c:.4f}",
                flush=True,
            )
        print(f"[sync] Completed {len(papers)} papers, total_cost=US${total_cost:.4f}")
        return

    # Batch API submit (chunked to stay well under OpenAI file size limits)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    chunk_size = max(1, args.chunk_size)
    chunks = [papers[i : i + chunk_size] for i in range(0, len(papers), chunk_size)]
    submitted_ids: list[str] = []

    for part_idx, chunk in enumerate(chunks, 1):
        suffix = f"-part{part_idx}" if len(chunks) > 1 else ""
        jsonl_path = BATCH_DIR / f"rebuttal-atlas-{stamp}{suffix}.jsonl"
        with jsonl_path.open("w", encoding="utf-8") as fh:
            for p in chunk:
                line = {
                    "custom_id": p["paper_id"],
                    "method": "POST",
                    "url": "/v1/responses",
                    "body": build_request_body(p, args.model, args.reasoning),
                }
                fh.write(json.dumps(line, ensure_ascii=False) + "\n")

        size_mb = jsonl_path.stat().st_size / (1024 * 1024)
        print(f"[submit] Uploading part {part_idx}/{len(chunks)} ({len(chunk)} papers, {size_mb:.1f} MB)...", flush=True)
        uploaded = client.files.create(file=jsonl_path.open("rb"), purpose="batch")
        batch = client.batches.create(
            input_file_id=uploaded.id,
            endpoint="/v1/responses",
            completion_window="24h",
            metadata={
                "project": "rebuttal-atlas",
                "model": args.model,
                "part": f"{part_idx}/{len(chunks)}",
                "count": str(len(chunk)),
            },
        )
        meta = {
            "batch_id": batch.id,
            "model": args.model,
            "reasoning": args.reasoning,
            "part": f"{part_idx}/{len(chunks)}",
            "count": len(chunk),
            "input_file_id": uploaded.id,
            "jsonl": str(jsonl_path),
        }
        (BATCH_DIR / f"{batch.id}.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        submitted_ids.append(batch.id)
        print(
            f"[submit] Part {part_idx}/{len(chunks)} -> Batch ID: {batch.id} ({len(chunk)} papers, model={args.model})",
            flush=True,
        )

    print(f"\n[submit] All {len(submitted_ids)} batch job(s) submitted: {', '.join(submitted_ids)}", flush=True)


if __name__ == "__main__":
    main()
