#!/usr/bin/env python3
"""Checkpoint current contract answers without rendering or running final validation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from coverage_report import build_coverage
from common import (
    audit_value, contract_fields, load_json, output_contract, read_jsonl, save_json,
    set_audit_value, sha256_file, utc_now,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--answers", required=True, help="JSON object of current best contract answers")
    args = parser.parse_args()
    output = Path(args.output)
    case = load_json(args.case)
    fields = contract_fields(output_contract(case))
    answers = load_json(args.answers)
    if not isinstance(answers, dict):
        parser.error("--answers must contain a JSON object")
    unknown = sorted(set(answers) - set(fields))
    if unknown:
        parser.error(f"Answers contain undeclared output_contract fields: {unknown}")
    result = load_json(output / "result.json")
    if not isinstance(result, dict):
        parser.error("result.json must contain an object; run scaffold_case.py first")
    manifest_path = output / "run_manifest.json"
    manifest = load_json(manifest_path) if manifest_path.exists() else {}
    if not manifest.get("input_case_sha256"):
        parser.error("Missing initialized input provenance; rerun scaffold_case.py before checkpointing")
    if sha256_file(args.case) != manifest.get("input_case_sha256"):
        parser.error("case.json changed since initialization; refusing to save stale answers")
    task_value = manifest.get("input_task")
    task_path = Path(str(task_value)) if task_value else None
    current_task_hash = sha256_file(task_path) if task_path is not None and task_path.exists() else None
    if manifest.get("task_sha256") != current_task_hash:
        parser.error("task.md changed since initialization; refusing to save stale answers")
    sources = audit_value(result, "sources", fields)
    for source in sources if isinstance(sources, list) else []:
        if not isinstance(source, dict) or not source.get("path"):
            continue
        source_path = Path(str(source["path"]))
        if not source_path.is_file() or sha256_file(source_path) != source.get("sha256"):
            parser.error(f"Source changed or unavailable since initialization: {source.get('source_id')}")
    for key, value in answers.items():
        if key != "case_id":
            result[key] = value
    set_audit_value(result, "status", "partial", fields)
    set_audit_value(result, "status_reason",
                    "Checkpoint saved with current best answers; reading and final validation may remain incomplete.", fields)
    changes = audit_value(result, "change_records", fields)
    if not isinstance(changes, list):
        changes = []
    changes.append({"timestamp": utc_now(), "actor": "agent", "action": "checkpoint_answers",
                    "details": f"Saved {len(answers)} current contract answers without claiming final validation."})
    set_audit_value(result, "change_records", changes, fields)
    save_json(output / "result.json", result)
    save_json(output / "answer_coverage.json", build_coverage(
        result, read_jsonl(output / "notes.jsonl"), read_jsonl(output / "evidence.jsonl"), fields))
    save_json(output / "validation_report.json", {
        "ok": False, "final_check": False, "validated_at": utc_now(),
        "errors": ["Checkpoint changed answers; final rendering and validation have not been rerun"],
        "warnings": [],
    })
    print(json.dumps({"ok": True, "checkpoint": True, "saved_fields": sorted(answers),
                      "status": "partial", "final_validation_required": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
