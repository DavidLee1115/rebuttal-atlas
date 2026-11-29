#!/usr/bin/env python3
"""Download and normalize public OpenReview ICLR peer-review & rebuttal datasets from HuggingFace.

Uses HuggingFace Datasets Server API (zero heavy dependencies, fully resumable local JSONL cache).
Primary verified dataset: smallari/openreview-iclr2024-peer-reviews-RAW (7,404 papers with reviews + decisions).
Also supports adding any additional HF dataset IDs once inspected.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import ssl
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CORPUS_PATH = ROOT / "data" / "corpus.jsonl"

CTX = ssl.create_default_context()
HDRS = {"User-Agent": "RebuttalAtlas/0.1", "Accept": "application/json"}

RATING_RE = re.compile(r"\b(\d+(?:\.\d+)?)\b")


def fetch_json(url: str, timeout: int = 30) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            req = Request(url, headers=HDRS)
            with urlopen(req, timeout=timeout, context=CTX) as resp:
                return json.loads(resp.read(15_000_000).decode("utf-8", errors="replace"))
        except Exception as exc:
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed fetching {url}: {last_exc}")


def parse_score(val: Any) -> float | None:
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        m = RATING_RE.search(val)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                return None
    return None


def classify_decision(decision_str: str, label: Any = None) -> tuple[bool | None, str]:
    d = (decision_str or "").strip().lower()
    if "oral" in d:
        return True, "accept_oral"
    if "spotlight" in d:
        return True, "accept_spotlight"
    if "poster" in d or "accept" in d:
        return True, "accept_poster"
    if "withdraw" in d:
        return False, "withdrawn"
    if "desk reject" in d:
        return False, "desk_reject"
    if "reject" in d:
        return False, "reject"
    if label in (1, True, "1", "accept"):
        return True, "accept_poster"
    if label in (0, False, "0", "reject"):
        return False, "reject"
    return None, "unknown"


def normalize_reviews(raw_reviews: Any) -> tuple[list[dict[str, Any]], list[float], str]:
    """Normalize heterogeneous HF OpenReview review structures into compact clean reviews + text."""
    reviews_out: list[dict[str, Any]] = []
    scores: list[float] = []

    if isinstance(raw_reviews, str):
        try:
            raw_reviews = json.loads(raw_reviews)
        except Exception:
            raw_reviews = [{"text": raw_reviews}]

    if not isinstance(raw_reviews, list):
        return [], [], ""

    chunks: list[str] = []
    for idx, rev in enumerate(raw_reviews, 1):
        if isinstance(rev, str):
            text = rev.strip()
            reviews_out.append({"idx": idx, "rating": None, "confidence": None, "text": text[:3000]})
            chunks.append(f"[Review {idx}]\n{text[:2400]}")
            continue
        if not isinstance(rev, dict):
            continue

        # Support both flat dicts and OpenReview content-nested dicts
        c = rev.get("content") if isinstance(rev.get("content"), dict) else rev
        rating_raw = c.get("rating") or c.get("score") or c.get("recommendation") or rev.get("rating")
        if isinstance(rating_raw, dict):
            rating_raw = rating_raw.get("value")
        conf_raw = c.get("confidence") or rev.get("confidence")
        if isinstance(conf_raw, dict):
            conf_raw = conf_raw.get("value")

        rating = parse_score(rating_raw)
        conf = parse_score(conf_raw)
        if rating is not None:
            scores.append(rating)

        parts: list[str] = []
        for field in (
            "summary",
            "strengths",
            "weaknesses",
            "questions",
            "limitations",
            "main_review",
            "review",
            "comment",
            "rebuttal",
            "author_response",
            "text",
        ):
            v = c.get(field)
            if isinstance(v, dict):
                v = v.get("value")
            if isinstance(v, str) and v.strip():
                parts.append(f"{field}: {v.strip()}")

        combined = "\n".join(parts) if parts else json.dumps(c, ensure_ascii=False)[:2000]
        reviews_out.append(
            {
                "idx": idx,
                "rating": rating,
                "confidence": conf,
                "rating_raw": str(rating_raw or ""),
                "text": combined[:3200],
            }
        )
        score_tag = f" (rating={rating:g})" if rating is not None else ""
        chunks.append(f"[Review {idx}{score_tag}]\n{combined[:2400]}")

    return reviews_out, scores, "\n\n".join(chunks)


def fetch_hf_dataset(
    *,
    dataset: str,
    config: str,
    split: str,
    max_rows: int,
    page_size: int = 100,
    delay: float = 0.25,
) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = dataset.replace("/", "__") + f"__{split}.jsonl"
    out_path = RAW_DIR / safe_name

    # Resume from existing lines
    existing = 0
    if out_path.exists():
        with out_path.open("r", encoding="utf-8") as fh:
            existing = sum(1 for _ in fh)
    print(f"[fetch] {dataset} ({config}/{split}) existing={existing} target={max_rows}", flush=True)

    offset = existing
    with out_path.open("a", encoding="utf-8") as fh:
        while offset < max_rows:
            length = min(page_size, max_rows - offset)
            url = "https://datasets-server.huggingface.co/rows?" + urlencode(
                {"dataset": dataset, "config": config, "split": split, "offset": offset, "length": length}
            )
            data = fetch_json(url)
            rows = data.get("rows", [])
            if not rows:
                break
            for item in rows:
                fh.write(json.dumps(item.get("row", {}), ensure_ascii=False) + "\n")
            fh.flush()
            offset += len(rows)
            print(f"  fetched {offset}/{max_rows} rows...", flush=True)
            if len(rows) < length:
                break
            time.sleep(delay)

    return out_path


def build_normalized_corpus(raw_files: list[Path], max_papers: int = 0) -> None:
    seen_ids: set[str] = set()
    records: list[dict[str, Any]] = []

    for rf in raw_files:
        if not rf.exists():
            continue
        with rf.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                pid = str(row.get("paper_id") or row.get("id") or row.get("forum") or "").strip()
                title = str(row.get("title") or "").strip()
                if not pid or not title or pid in seen_ids:
                    continue
                reviews_list, scores, review_text = normalize_reviews(row.get("reviews"))
                if not review_text or len(review_text) < 250:
                    continue

                accepted, decision_tier = classify_decision(str(row.get("decision") or ""), row.get("label"))
                avg_score = round(sum(scores) / len(scores), 2) if scores else None
                min_score = min(scores) if scores else None
                max_score = max(scores) if scores else None
                spread = round(max_score - min_score, 2) if (min_score is not None and max_score is not None) else None

                # Borderline / turnaround signal: avg score in [4.5, 6.5] or wide reviewer disagreement (spread >= 2)
                is_borderline = bool(
                    (avg_score is not None and 4.5 <= avg_score <= 6.5)
                    or (spread is not None and spread >= 2.0)
                )

                seen_ids.add(pid)
                records.append(
                    {
                        "paper_id": pid,
                        "venue": str(row.get("venue") or "ICLR"),
                        "year": int(row.get("year") or 2024),
                        "title": title,
                        "abstract": str(row.get("abstract") or "")[:2200],
                        "decision_raw": str(row.get("decision") or ""),
                        "decision_tier": decision_tier,
                        "accepted": accepted,
                        "review_count": len(reviews_list),
                        "scores": scores,
                        "avg_score": avg_score,
                        "score_spread": spread,
                        "is_borderline": is_borderline,
                        "reviews_digest": review_text[:11_000],
                        "source_dataset": rf.name,
                    }
                )

    # Prioritize borderline / contested papers + balanced accept/reject mix if capping
    records.sort(
        key=lambda r: (
            0 if r["is_borderline"] else 1,
            -(r["score_spread"] or 0.0),
            -r["review_count"],
            r["paper_id"],
        )
    )
    if max_papers > 0:
        records = records[:max_papers]

    CORPUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CORPUS_PATH.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    acc = sum(1 for r in records if r["accepted"] is True)
    rej = sum(1 for r in records if r["accepted"] is False)
    bl = sum(1 for r in records if r["is_borderline"])
    print(
        f"[corpus] Built {len(records)} normalized papers -> {CORPUS_PATH} "
        f"(accepted={acc}, rejected={rej}, borderline_or_contested={bl})",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch & normalize public OpenReview ICLR peer-review datasets")
    parser.add_argument("--dataset", default="smallari/openreview-iclr2024-peer-reviews-RAW")
    parser.add_argument("--config", default="default")
    parser.add_argument("--split", default="raw")
    parser.add_argument("--max-rows", type=int, default=4000)
    parser.add_argument("--max-corpus", type=int, default=3500)
    parser.add_argument("--build-only", action="store_true")
    args = parser.parse_args()

    if not args.build_only:
        fetch_hf_dataset(
            dataset=args.dataset,
            config=args.config,
            split=args.split,
            max_rows=args.max_rows,
        )

    raw_files = sorted(RAW_DIR.glob("*.jsonl")) if RAW_DIR.exists() else []
    build_normalized_corpus(raw_files, max_papers=args.max_corpus)


if __name__ == "__main__":
    main()
