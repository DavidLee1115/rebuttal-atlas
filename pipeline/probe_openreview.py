#!/usr/bin/env python3
"""Check documented public OpenReview API endpoints and HuggingFace open datasets for ICLR/NeurIPS reviews."""

from __future__ import annotations

import json
import ssl
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CTX = ssl.create_default_context()


def try_get(label: str, url: str, headers: dict[str, str] | None = None) -> None:
    hdrs = {"Accept": "application/json", **(headers or {})}
    req = Request(url, headers=hdrs)
    try:
        with urlopen(req, timeout=20, context=CTX) as resp:
            raw = resp.read(200_000).decode("utf-8", errors="replace")
            data = json.loads(raw)
            if isinstance(data, dict):
                keys = list(data.keys())[:8]
                cnt = data.get("count", len(data.get("notes", [])))
                print(f"[OK] {label}: status={resp.status} count={cnt} keys={keys}")
                notes = data.get("notes", [])
                if notes:
                    n = notes[0]
                    c = n.get("content", {})
                    t = c.get("title")
                    if isinstance(t, dict):
                        t = t.get("value")
                    v = c.get("venue")
                    if isinstance(v, dict):
                        v = v.get("value")
                    replies = (n.get("details") or {}).get("replies", [])
                    print(f"     sample id={n.get('id')} venue={v!r} title={str(t)[:60]!r} replies={len(replies)}")
            elif isinstance(data, list):
                print(f"[OK] {label}: status={resp.status} items={len(data)}")
                for item in data[:8]:
                    print(f"     - {item.get('id')} (downloads={item.get('downloads')}, likes={item.get('likes')})")
    except HTTPError as exc:
        body = exc.read(300).decode("utf-8", errors="replace")
        print(f"[HTTP {exc.code}] {label}: {body[:180]}")
    except Exception as exc:
        print(f"[ERR] {label}: {exc}")


def main() -> None:
    # 1. Check OpenReview API v2 with default openreview-py style headers (no custom UA)
    try_get(
        "OpenReview v2 ICLR 2025 (requests-like UA)",
        "https://api2.openreview.net/notes?invitation=ICLR.cc/2025/Conference/-/Submission&limit=2&details=replies",
        headers={"User-Agent": "openreview-py"},
    )
    try_get(
        "OpenReview v2 ICLR 2024 (no details)",
        "https://api2.openreview.net/notes?invitation=ICLR.cc/2024/Conference/-/Submission&limit=2",
        headers={"User-Agent": "python-requests/2.32.3"},
    )
    try_get(
        "OpenReview v1 ICLR 2023",
        "https://api.openreview.net/notes?invitation=ICLR.cc/2023/Conference/-/Blind_Submission&limit=2&details=directReplies",
        headers={"User-Agent": "openreview-py"},
    )
    # 2. Check HuggingFace public datasets API for OpenReview / ICLR / Rebuttal datasets
    try_get(
        "HF datasets: openreview iclr",
        "https://huggingface.co/api/datasets?" + urlencode({"search": "openreview", "sort": "downloads", "direction": "-1", "limit": 10}),
        headers={"User-Agent": "RebuttalAtlas/0.1"},
    )
    try_get(
        "HF datasets: rebuttal",
        "https://huggingface.co/api/datasets?" + urlencode({"search": "rebuttal", "sort": "downloads", "direction": "-1", "limit": 10}),
        headers={"User-Agent": "RebuttalAtlas/0.1"},
    )


if __name__ == "__main__":
    main()
