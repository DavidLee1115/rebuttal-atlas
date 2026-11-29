#!/usr/bin/env python3
"""Inspect ICLR 2024/2025/2026 HuggingFace datasets for reviews, rebuttals, score changes, and decisions."""

from __future__ import annotations

import json
import ssl
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CTX = ssl.create_default_context()
HDRS = {"User-Agent": "RebuttalAtlas/0.1", "Accept": "application/json"}


def get_json(url: str, max_bytes: int = 2_000_000) -> dict | list:
    for attempt in range(3):
        try:
            req = Request(url, headers=HDRS)
            with urlopen(req, timeout=25, context=CTX) as resp:
                return json.loads(resp.read(max_bytes).decode("utf-8", errors="replace"))
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1.0)
    raise RuntimeError("unreachable")


def inspect(ds_id: str) -> None:
    print(f"\n=== {ds_id} ===", flush=True)
    try:
        meta = get_json(f"https://huggingface.co/api/datasets/{ds_id}")
        files = [s.get("rfilename") for s in meta.get("siblings", []) if not s.get("rfilename", "").startswith(".")]
        print(f"  files({len(files)}): {files[:8]}", flush=True)
    except Exception as exc:
        print(f"  meta ERR: {exc}", flush=True)
        return

    try:
        splits = get_json("https://datasets-server.huggingface.co/splits?" + urlencode({"dataset": ds_id}))
        sp_list = splits.get("splits", []) if isinstance(splits, dict) else []
        if not sp_list:
            print("  no datasets-server splits", flush=True)
            return
        sp = sp_list[0]
        cfg, split = sp["config"], sp["split"]
        info = get_json("https://datasets-server.huggingface.co/info?" + urlencode({"dataset": ds_id, "config": cfg}))
        ds_info = info.get("dataset_info", {})
        num_rows = (ds_info.get("splits") or {}).get(split, {}).get("num_examples")
        features = list((ds_info.get("features") or {}).keys())
        print(f"  split={cfg}/{split} rows={num_rows} features={features[:25]}", flush=True)
        rows = get_json(
            "https://datasets-server.huggingface.co/rows?"
            + urlencode({"dataset": ds_id, "config": cfg, "split": split, "offset": 0, "length": 1}),
            max_bytes=5_000_000,
        ).get("rows", [])
        if rows:
            r = rows[0].get("row", {})
            for k, v in list(r.items())[:12]:
                s = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                print(f"    - {k}: {s[:220]}", flush=True)
    except Exception as exc:
        print(f"  rows ERR: {exc}", flush=True)


def main() -> None:
    candidates = [
        "MlouisBE/iclr-rebuttal-analysis",
        "QAQqaq/ICLR2025Openreview",
        "demfier/reviewertoo-iclr2025",
        "ai-conferences/ICLR2025",
        "weathon/iclr_2025",
        "weathon/iclr_2026",
        "Wendy-Fly/ICLR-2026",
        "davidheineman/iclr-2026",
        "smallari/openreview-iclr2024-peer-reviews-RAW",
        "ulab-ai/ResearchArcade-openreview-reviews",
    ]
    for ds in candidates:
        inspect(ds)


if __name__ == "__main__":
    main()
