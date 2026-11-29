#!/usr/bin/env python3
"""Check status or 4-way parallel stream-collect all 12 ICLR 2025 RebuttalAtlas Batch API jobs."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_batch import ANALYSIS_DIR, BATCH_DIR, _extract_output_text, calc_cost, load_dotenv_chain, record_usage

ICLR_2025_BATCH_IDS = [
    "batch_6b0bf2ce7bac81909052505e14529369",
    "batch_6b0bf2e8afe881908873617c9df81714",
    "batch_6b0bf303b6e48190baba8cb703d3708b",
    "batch_6b0bf31d86348190a9bd3b5b6e1ce5f1",
    "batch_6b0bf337c2288190815554d738c7e725",
    "batch_6b0bf352637c8190b4015ea8c5328a18",
    "batch_6b0bf36d3ff48190a0974603c7f9a67e",
    "batch_6b0bf38833708190a697924a14c16c27",
    "batch_6b0bf3a15d488190bb56eeab7fc00f82",
    "batch_6b0bf3ba45e88190a3a8fd9cf5e99907",
    "batch_6b0bf3d3c0a881909d958d645d53d70b",
    "batch_6b0bf3dfdc988190b9eb5e2a574d2911",
]


def _download_one(idx: int, bid: str, out_fid: str) -> tuple[int, str, Path]:
    from openai import OpenAI

    out_path = BATCH_DIR / f"{bid}.output.jsonl"
    if out_path.exists() and out_path.stat().st_size > 100_000:
        print(f"[download {idx:>2}/12] CACHED {bid} ({out_path.stat().st_size / (1024*1024):.1f} MB)", flush=True)
        return idx, bid, out_path

    client = OpenAI(timeout=600.0)
    tmp = out_path.with_suffix(".tmp.jsonl")
    for attempt in range(4):
        try:
            print(f"[download {idx:>2}/12] Starting {bid} (attempt {attempt + 1})...", flush=True)
            total_bytes = 0
            with client.files.with_streaming_response.content(out_fid) as resp:
                with tmp.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=262_144):
                        fh.write(chunk)
                        total_bytes += len(chunk)
            tmp.replace(out_path)
            print(f"[download {idx:>2}/12] DONE {bid} ({total_bytes / (1024*1024):.2f} MB)", flush=True)
            return idx, bid, out_path
        except Exception as exc:
            print(f"[download {idx:>2}/12] ERR {bid}: {exc}", flush=True)
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Failed downloading {bid}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    load_dotenv_chain()
    from openai import OpenAI

    client = OpenAI()
    completed_batches = []
    for idx, bid in enumerate(ICLR_2025_BATCH_IDS, 1):
        b = client.batches.retrieve(bid)
        c = b.request_counts
        print(f"[{idx:>2}/12] {bid} status={b.status:<12} completed={c.completed}/{c.total} failed={c.failed}", flush=True)
        if b.status == "completed" and b.output_file_id:
            completed_batches.append((idx, bid, b.output_file_id))

    if not args.collect:
        print(f"\nReady to collect: {len(completed_batches)}/12", flush=True)
        return

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    downloaded: list[tuple[int, str, Path]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(_download_one, idx, bid, fid) for idx, bid, fid in completed_batches]
        for fut in as_completed(futs):
            downloaded.append(fut.result())

    downloaded.sort(key=lambda x: x[0])

    # Avoid double-counting usage_log for already recorded batches
    grand_saved = grand_failed = grand_in = grand_out = 0
    grand_cost = 0.0
    for idx, bid, out_path in downloaded:
        saved = failed = tin = tout = 0
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            pid = row.get("custom_id", "")
            body = (row.get("response") or {}).get("body") or {}
            usage = body.get("usage") or {}
            tin += usage.get("input_tokens", 0)
            tout += usage.get("output_tokens", 0)
            txt = _extract_output_text(body)
            if not txt:
                failed += 1
                continue
            try:
                data = json.loads(txt)
                data["paper_id"] = pid
                data["model_used"] = "gpt-6.1-terra"
                data["analyzed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                (ANALYSIS_DIR / f"{pid}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                saved += 1
            except Exception:
                failed += 1
        cost = calc_cost("gpt-6.1-terra", tin, tout) * 0.5
        grand_saved += saved
        grand_failed += failed
        grand_in += tin
        grand_out += tout
        grand_cost += cost
        print(f"[parse {idx:>2}/12] {bid}: saved={saved} failed={failed} batch_cost=US${cost:.4f}", flush=True)

    record_usage("batch_analyze_2025_all12", "gpt-6.1-terra", grand_in, grand_out, grand_cost)
    print(
        f"\n[GRAND TOTAL ICLR 2025] batches={len(downloaded)}/12 saved={grand_saved} failed={grand_failed} "
        f"in={grand_in:,} out={grand_out:,} total_cost=US${grand_cost:.4f}",
        flush=True,
    )


if __name__ == "__main__":
    main()
