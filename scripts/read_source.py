#!/usr/bin/env python3
"""Read selected source blocks with optional neighbors and an explicit output budget."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any
from common import read_jsonl


def page_set(spec: str) -> set[int]:
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            start, end = int(start_text), int(end_text)
            if start < 1 or end < 1:
                raise ValueError("Pages must be positive")
            pages.update(range(min(start, end), max(start, end) + 1))
        else:
            page = int(part)
            if page < 1:
                raise ValueError("Pages must be positive")
            pages.add(page)
    return pages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", required=True)
    parser.add_argument("--pages", help="Physical pages such as 2,4-6")
    parser.add_argument("--block", action="append", default=[], help="Exact block ID; repeatable")
    parser.add_argument("--context", type=int, default=0)
    parser.add_argument("--max-chars", type=int, default=16000)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    if not args.pages and not args.block:
        parser.error("Select --pages or at least one --block")
    blocks = read_jsonl(Path(args.extracted) / "blocks.jsonl")
    try:
        pages = page_set(args.pages) if args.pages else set()
    except ValueError as error:
        parser.error(str(error))
    selected: set[int] = set()
    for index, block in enumerate(blocks):
        if block.get("page") in pages or block.get("block_id") in args.block:
            lo, hi = max(0, index - args.context), min(len(blocks), index + args.context + 1)
            selected.update(range(lo, hi))
    records: list[dict[str, Any]] = []
    total = 0
    truncated = False
    for index in sorted(selected):
        block = blocks[index]
        text = block.get("text", "")
        remaining = args.max_chars - total
        if remaining <= 0:
            truncated = True
            break
        if len(text) > remaining:
            text = text[:remaining]
            truncated = True
        records.append({"block_id": block.get("block_id"), "source_id": block.get("source_id"),
                        "physical_page": block.get("page"), "text": text,
                        "original_characters": len(block.get("text", "")),
                        "block_truncated": len(text) < len(block.get("text", ""))})
        total += len(text)
        if truncated:
            break
    payload = {"returned_blocks": len(records), "returned_characters": total,
               "output_truncated": truncated, "blocks": records}
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for record in records:
            marker = " [TRUNCATED]" if record["block_truncated"] else ""
            print(f"\n{record['block_id']} | physical p.{record['physical_page']}{marker}\n{record['text']}")
        if truncated:
            print("\n[Output budget reached; request a narrower page/block range.]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
