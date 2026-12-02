#!/usr/bin/env python3
"""Create a review-required section-map draft from real heading candidates and blocks."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from typing import Any
from common import case_identifier, load_json, read_jsonl, save_json


def heading_level(title: str) -> int:
    match = re.match(r"^([1-9]\d*(?:\.\d+)*)[.)]?\s+", title)
    if match:
        return match.group(1).count(".") + 1
    if re.match(r"^第[一二三四五六七八九十百0-9]+[章节篇]\s*", title):
        return 1
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", required=True)
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    extracted = Path(args.extracted)
    destination = Path(args.output)
    if destination.exists():
        parser.error(f"Refusing to overwrite existing section map: {destination}")
    document = load_json(extracted / "document.json")
    source_id = document.get("source_id")
    headings = read_jsonl(extracted / "heading_candidates.jsonl")
    blocks = read_jsonl(extracted / "blocks.jsonl")
    block_order = {block.get("block_id"): index for index, block in enumerate(blocks)}
    headings.sort(key=lambda item: (item.get("page", 0), block_order.get(item.get("block_id"), 0)))
    sections: list[dict[str, Any]] = []
    stack: list[tuple[int, str]] = []
    for heading in headings:
        title = heading.get("heading_candidate")
        if not title or not heading.get("block_id"):
            continue
        level = heading_level(title)
        while stack and stack[-1][0] >= level:
            stack.pop()
        path = [item[1] for item in stack] + [title]
        stack.append((level, title))
        sections.append({"section_id": f"SEC{len(sections) + 1:03d}", "source_id": source_id,
                         "title": title, "section_path": path, "start_physical_page": heading.get("page"),
                         "end_physical_page": heading.get("page"), "source_block_id": heading.get("block_id"),
                         "summary_note_ids": []})
    for index, section in enumerate(sections):
        section["end_physical_page"] = (sections[index + 1]["start_physical_page"]
                                         if index + 1 < len(sections) else document.get("page_count"))
    save_json(destination, {"case_id": case_identifier(load_json(args.case)), "sections": sections,
                            "page_label_map": [],
                            "reading_order_notes": ["DRAFT: verify candidates, hierarchy, page ranges, and reading order against the source."],
                            "review_required": True})
    print(json.dumps({"ok": True, "draft": True, "source_id": source_id,
                      "sections": len(sections), "output": str(destination)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
