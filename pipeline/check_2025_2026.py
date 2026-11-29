#!/usr/bin/env python3
"""Check exact configs, row counts, and sample fields for demfier/reviewertoo-iclr2025 and davidheineman/iclr-2026."""

from __future__ import annotations

import json
import ssl
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CTX = ssl.create_default_context()
HDRS = {"User-Agent": "RebuttalAtlas/0.1", "Accept": "application/json"}


def get_json(url: str) -> dict:
    with urlopen(Request(url, headers=HDRS), timeout=25, context=CTX) as resp:
        return json.loads(resp.read(5_000_000).decode("utf-8", errors="replace"))


def main() -> None:
    for ds in ("demfier/reviewertoo-iclr2025", "davidheineman/iclr-2026"):
        print(f"\n=== {ds} ===")
        sp = get_json("https://datasets-server.huggingface.co/splits?" + urlencode({"dataset": ds}))
        for item in sp.get("splits", []):
            cfg, split = item["config"], item["split"]
            info = get_json("https://datasets-server.huggingface.co/info?" + urlencode({"dataset": ds, "config": cfg}))
            n = (info.get("dataset_info", {}).get("splits") or {}).get(split, {}).get("num_examples")
            print(f"  config={cfg} split={split} rows={n}")
        # Sample 10 rows from the largest split
        best = sp["splits"][-1]
        rows = get_json(
            "https://datasets-server.huggingface.co/rows?"
            + urlencode({"dataset": ds, "config": best["config"], "split": best["split"], "offset": 0, "length": 10})
        ).get("rows", [])
        if ds == "demfier/reviewertoo-iclr2025":
            decs = [r["row"].get("decision") for r in rows]
            has_meta = sum(1 for r in rows if r["row"].get("metareview"))
            rev0 = str(rows[0]["row"].get("reviews"))[:300]
            print(f"  decisions={decs}")
            print(f"  has_metareview={has_meta}/10 | sample_review={rev0}")
        else:
            vtypes = [r["row"].get("venue_type") for r in rows]
            venues = [r["row"].get("venue") for r in rows]
            print(f"  venue_types={vtypes}")
            print(f"  venues={venues[:5]}")


if __name__ == "__main__":
    main()
