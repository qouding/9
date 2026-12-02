#!/usr/bin/env python3
"""Build a deterministic answer-item coverage map without claiming semantic correctness."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from common import (
    audit_mapping, contract_fields, iter_evidence_references, load_json,
    output_contract, read_jsonl, save_json,
)


def answer_items(value: Any, path: str) -> list[tuple[str, Any]]:
    """Expose array entries and object properties for item-level review."""
    if isinstance(value, list):
        rows = [(f"{path}[{index}]", item) for index, item in enumerate(value)]
        return rows or [(path, value)]
    if isinstance(value, dict):
        substantive = {key: item for key, item in value.items() if key != "evidence_ids"}
        rows = [(f"{path}.{key}", item) for key, item in substantive.items()]
        return rows or [(path, value)]
    return [(path, value)]


def evidence_ids(value: Any, path: str) -> list[str]:
    return sorted({str(item) for _, references in iter_evidence_references(value, path)
                   if isinstance(references, list) for item in references})


def build_coverage(result: dict[str, Any], notes: list[dict[str, Any]],
                   evidence: list[dict[str, Any]], fields: list[str]) -> dict[str, Any]:
    metadata = audit_mapping(result)
    mapping = metadata.get("field_notes", result.get("field_notes", {}))
    if not isinstance(mapping, dict):
        mapping = {}
    note_ids = {note.get("note_id") for note in notes}
    evidence_ids_valid = {record.get("evidence_id") for record in evidence}
    item_note_map: dict[str, list[str]] = {}
    declared_answer_paths: set[str] = set()
    for note in notes:
        note_id = note.get("note_id")
        paths = note.get("answer_paths", [])
        if not isinstance(note_id, str) or not isinstance(paths, list):
            continue
        for path in paths:
            if isinstance(path, str) and path:
                declared_answer_paths.add(path)
                item_note_map.setdefault(path, []).append(note_id)
    rows: list[dict[str, Any]] = []
    for field in fields:
        if field == "case_id" or field not in result:
            continue
        value = result[field]
        mapped = mapping.get(field, [])
        mapped = [item for item in mapped if isinstance(item, str)] if isinstance(mapped, list) else []
        field_direct = evidence_ids(value, field)
        items = answer_items(value, field)
        for path, item in items:
            direct = evidence_ids(item, path)
            item_notes = item_note_map.get(path, [])
            if direct or item_notes:
                granularity = "item"
            elif mapped or field_direct:
                granularity = "field"
            else:
                granularity = "none"
            rows.append({
                "answer_path": path,
                "contract_field": field,
                "field_note_ids": mapped,
                "field_note_ids_exist": [item in note_ids for item in mapped],
                "item_note_ids": item_notes,
                "item_note_ids_exist": [item in note_ids for item in item_notes],
                "direct_evidence_ids": direct,
                "direct_evidence_ids_exist": [item in evidence_ids_valid for item in direct],
                "field_evidence_ids": field_direct,
                "field_evidence_ids_exist": [item in evidence_ids_valid for item in field_direct],
                "linkage_granularity": granularity,
                "semantic_review_required": True,
            })
    covered_paths = {row["answer_path"] for row in rows}
    return {
        "case_id": result.get("case_id"),
        "answer_item_count": len(rows),
        "item_direct_evidence_count": sum(bool(row["direct_evidence_ids"]) for row in rows),
        "item_mapped_note_count": sum(bool(row["item_note_ids"]) for row in rows),
        "field_inherited_item_count": sum(row["linkage_granularity"] == "field" for row in rows),
        "unlinked_item_count": sum(row["linkage_granularity"] == "none" for row in rows),
        "unresolved_answer_paths": sorted(declared_answer_paths - covered_paths),
        "items": rows,
        "interpretation": "Item notes or direct evidence support item-level review; field-level links still require item-by-item semantic review. No linkage proves scientific correctness.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args()
    output = Path(args.output)
    result = load_json(output / "result.json")
    fields = contract_fields(output_contract(load_json(args.case)))
    report = build_coverage(result, read_jsonl(output / "notes.jsonl"),
                            read_jsonl(output / "evidence.jsonl"), fields)
    save_json(output / "answer_coverage.json", report)
    print(json.dumps({"ok": True, "answer_items": report["answer_item_count"],
                      "unlinked_items": report["unlinked_item_count"],
                      "semantic_review_required": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
