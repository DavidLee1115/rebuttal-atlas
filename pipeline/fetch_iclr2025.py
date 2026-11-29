#!/usr/bin/env python3
"""Download and normalize full ICLR 2025 peer-review + metareview dataset (demfier/reviewertoo-iclr2025).

Downloads iclr2025_full (11,672 papers) via HuggingFace Datasets Server API with full resumability,
and writes clean normalized records to data/corpus_2025.jsonl (ready for analyze_batch.py).
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import re
import ssl
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "demfier__reviewertoo-iclr2025__full.jsonl"
CORPUS_2025_PATH = ROOT / "data" / "corpus_2025.jsonl"

CTX = ssl.create_default_context()
HDRS = {"User-Agent": "RebuttalAtlas/0.1", "Accept": "application/json", "Accept-Encoding": "gzip"}
NUM_RE = re.compile(r"\b(\d+(?:\.\d+)?)\b")


def fetch_json(url: str, timeout: int = 35) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(5):
        try:
            with urlopen(Request(url, headers=HDRS), timeout=timeout, context=CTX) as resp:
                raw = resp.read(25_000_000)
                if "gzip" in (resp.headers.get("Content-Encoding") or "").lower():
                    raw = gzip.decompress(raw)
                return json.loads(raw.decode("utf-8", errors="replace"))
        except Exception as exc:
            last_exc = exc
            time.sleep(min(10.0, 1.5 * (attempt + 1)))
    raise RuntimeError(f"Failed fetching {url}: {last_exc}")


def classify_decision(dec: str, binary: str) -> tuple[bool | None, str]:
    d = (dec or "").strip().lower()
    b = (binary or "").strip().lower()
    if "oral" in d:
        return True, "accept_oral"
    if "spotlight" in d:
        return True, "accept_spotlight"
    if "poster" in d or "accept" in d or b == "accept":
        return True, "accept_poster"
    if "withdraw" in d:
        return False, "withdrawn"
    if "desk" in d:
        return False, "desk_reject"
    if "reject" in d or b == "reject":
        return False, "reject"
    return None, "unknown"


def parse_scores(raw_scores: Any) -> list[float]:
    if isinstance(raw_scores, list):
        out = []
        for s in raw_scores:
            if isinstance(s, (int, float)):
                out.append(float(s))
            elif isinstance(s, str):
                m = NUM_RE.search(s)
                if m:
                    out.append(float(m.group(1)))
        return out
    if isinstance(raw_scores, str):
        try:
            parsed = json.loads(raw_scores)
            if isinstance(parsed, list):
                return parse_scores(parsed)
        except Exception:
            pass
        return [float(x) for x in NUM_RE.findall(raw_scores)]
    return []


def clean_thread_text(reviews: Any, metareview: Any) -> str:
    parts: list[str] = []
    if isinstance(metareview, str) and metareview.strip():
        parts.append(f"[Area Chair Metareview]\n{metareview.strip()[:2600]}")

    if isinstance(reviews, str):
        txt = re.sub(r"</?thread(?:_object)?>|</?content>", "", reviews)
        txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
        if txt:
            parts.append(txt[:8500])
    elif isinstance(reviews, list):
        for idx, r in enumerate(reviews, 1):
            s = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
            parts.append(f"[Review {idx}]\n{s[:2200]}")

    return "\n\n".join(parts)[:11_000]


def download_iclr2025(max_rows: int = 12000, page_size: int = 25, delay: float = 0.2) -> None:
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = 0
    if RAW_PATH.exists():
        with RAW_PATH.open("r", encoding="utf-8") as fh:
            existing = sum(1 for _ in fh)
    print(f"[iclr2025] demfier/reviewertoo-iclr2025 (iclr2025_full/train) existing={existing} target={max_rows}", flush=True)

    offset = existing
    with RAW_PATH.open("a", encoding="utf-8") as fh:
        while offset < max_rows:
            cur_len = min(page_size, max_rows - offset)
            rows = None
            for try_len in (cur_len, max(1, cur_len // 2), 5):
                url = "https://datasets-server.huggingface.co/rows?" + urlencode(
                    {
                        "dataset": "demfier/reviewertoo-iclr2025",
                        "config": "iclr2025_full",
                        "split": "train",
                        "offset": offset,
                        "length": try_len,
                    }
                )
                try:
                    data = fetch_json(url)
                    rows = data.get("rows", [])
                    cur_len = try_len
                    break
                except Exception as exc:
                    print(f"  ! retry offset={offset} len={try_len} failed ({exc}); shrinking page...", flush=True)
            if rows is None:
                # Skip stubborn single record if needed rather than aborting entire download
                offset += 1
                continue
            if not rows:
                break
            for item in rows:
                fh.write(json.dumps(item.get("row", {}), ensure_ascii=False) + "\n")
            fh.flush()
            offset += len(rows)
            if offset % 500 < len(rows) or len(rows) < cur_len:
                print(f"  fetched {offset} rows...", flush=True)
            if len(rows) < cur_len:
                break
            time.sleep(delay)


def build_corpus(max_papers: int = 0) -> None:
    seen: set[str] = set()
    records: list[dict[str, Any]] = []
    with RAW_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            pid = str(row.get("paper_id") or "").strip()
            title = str(row.get("title") or "").strip()
            if not pid or not title or pid in seen:
                continue
            digest = clean_thread_text(row.get("reviews"), row.get("metareview"))
            if len(digest) < 250:
                continue
            accepted, tier = classify_decision(str(row.get("decision") or ""), str(row.get("decision_binary") or ""))
            if tier == "desk_reject":
                continue
            scores = parse_scores(row.get("reviewer_scores"))
            avg_score = round(sum(scores) / len(scores), 2) if scores else None
            spread = round(max(scores) - min(scores), 2) if len(scores) >= 2 else None
            is_bl = bool((avg_score is not None and 4.5 <= avg_score <= 6.5) or (spread is not None and spread >= 2.0))

            seen.add(pid)
            records.append(
                {
                    "paper_id": pid,
                    "venue": "ICLR.cc",
                    "year": 2025,
                    "title": title,
                    "abstract": str(row.get("abstract") or "")[:2000],
                    "primary_area": str(row.get("primary_area") or ""),
                    "decision_raw": str(row.get("decision") or ""),
                    "decision_tier": tier,
                    "accepted": accepted,
                    "review_count": int(row.get("num_reviewers") or len(scores)),
                    "scores": scores,
                    "avg_score": avg_score,
                    "score_spread": spread,
                    "is_borderline": is_bl,
                    "has_metareview": bool(str(row.get("metareview") or "").strip()),
                    "reviews_digest": digest,
                    "source_dataset": "demfier__reviewertoo-iclr2025__full.jsonl",
                }
            )

    # Prioritize papers with metareviews + borderline/contested + balanced outcomes if capping
    records.sort(
        key=lambda r: (
            0 if r["has_metareview"] else 1,
            0 if r["is_borderline"] else 1,
            -(r["score_spread"] or 0.0),
            r["paper_id"],
        )
    )
    if max_papers > 0:
        records = records[:max_papers]

    with CORPUS_2025_PATH.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    acc = sum(1 for r in records if r["accepted"] is True)
    rej = sum(1 for r in records if r["accepted"] is False)
    meta = sum(1 for r in records if r["has_metareview"])
    print(
        f"[iclr2025] Built {len(records)} normalized papers -> {CORPUS_2025_PATH} "
        f"(accepted={acc}, rejected={rej}, with_metareview={meta})",
        flush=True,
    )


def load_from_parquet(parquet_path: Path) -> None:
    """Convert downloaded HuggingFace Parquet file directly into RAW_PATH JSONL."""
    import pyarrow.parquet as pq

    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    table = pq.read_table(str(parquet_path))
    rows = table.to_pylist()
    with RAW_PATH.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    print(f"[iclr2025] Converted {len(rows)} parquet rows -> {RAW_PATH}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch & normalize full ICLR 2025 OpenReview dataset")
    parser.add_argument("--max-rows", type=int, default=12000)
    parser.add_argument("--max-corpus", type=int, default=0)
    parser.add_argument("--from-parquet", default="")
    parser.add_argument("--build-only", action="store_true")
    args = parser.parse_args()

    if args.from_parquet:
        load_from_parquet(Path(args.from_parquet))
    elif not args.build_only:
        download_iclr2025(max_rows=args.max_rows)
    build_corpus(max_papers=args.max_corpus)


if __name__ == "__main__":
    main()
