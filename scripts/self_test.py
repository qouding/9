#!/usr/bin/env python3
"""Dependency-free synthetic regression tests; never uses benchmark cases or answers."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from common import (
    contract_fields, output_contract, placeholder_for_contract,
    required_contract_fields, validate_contract_value,
)
from coverage_report import build_coverage

SCRIPT_DIR = Path(__file__).resolve().parent
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def invoke(command: list[str], expected: int = 0) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(command, capture_output=True, text=True, env=ENV, check=False, timeout=60)
    if completed.returncode != expected:
        raise AssertionError(f"Expected exit {expected}, got {completed.returncode}: {command}\n{completed.stdout}\n{completed.stderr}")
    return completed


def dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    variants = [
        ({"fields": {"title": {"type": "string"}, "type": {"type": "string"}}}, ["title", "type"]),
        ({"properties": {"answer": {"type": "object"}}}, ["answer"]),
        ([{"name": "answer", "type": "string"}, {"name": "items", "type": "array"}], ["answer", "items"]),
        ({"title": {"type": "string"}, "description": {"type": "string"}}, ["title", "description"]),
        ({"fields": {"type": "string"}}, ["type"]),
        ({"$schema": "https://json-schema.org/draft/2020-12/schema", "$ref": "#/$defs/Root",
          "$defs": {"Root": {"type": "object", "properties": {"answer": {"type": "string"}}}}}, ["answer"]),
    ]
    for contract, expected in variants:
        check(contract_fields(contract) == expected, f"Contract fields mismatch: {contract}")
    check(output_contract({"case": {"output_contract": {"fields": ["x"]}}}) == {"fields": ["x"]}, "Nested contract")
    check(contract_fields({"properties": {"type": "string"}, "title": {"type": "string"}}) == ["properties", "title"],
          "Direct mapping with a properties field")
    check(contract_fields({"type": "object", "title": "string"}) == ["type", "title"], "Shorthand type/title mapping")
    ref_contract = {"$defs": {"Text": {"type": "string"}}, "type": "object",
                    "properties": {"answer": {"$ref": "#/$defs/Text"}}}
    check(validate_contract_value(42, {"$ref": "#/$defs/Text"}, "answer", allow_placeholder=False, root=ref_contract),
          "Property-level $ref must enforce its target type")
    combined = {"type": "object", "allOf": [
        {"properties": {"required_answer": {"type": "string"}}, "required": ["required_answer"]},
        {"properties": {"optional_answer": {"type": "integer", "minimum": 1}}}]}
    check(contract_fields(combined) == ["required_answer", "optional_answer"], "allOf field discovery")
    check(required_contract_fields(combined) == {"required_answer"}, "allOf required-field discovery")
    check(not validate_contract_value("ABC-12", {"const": "ABC-12"}, "x", allow_placeholder=False), "const valid")
    check(validate_contract_value("other", {"const": "ABC-12"}, "x", allow_placeholder=False), "const invalid")
    check(not validate_contract_value(2, {"anyOf": [{"type": "string"}, {"type": "integer"}]}, "x", allow_placeholder=False),
          "anyOf valid")
    check(not validate_contract_value(None, {"anyOf": [{"type": "string"}, {"type": "null"}]}, "x", allow_placeholder=False),
          "anyOf nullable valid")
    check(validate_contract_value(None, {"anyOf": [{"type": "string"}, {"type": "integer"}]}, "x", allow_placeholder=False),
          "anyOf null invalid")
    check(validate_contract_value(2, {"oneOf": [{"type": "integer"}, {"type": "number"}]}, "x", allow_placeholder=False),
          "oneOf ambiguity rejected")
    check(validate_contract_value("forbidden", {"not": {"const": "forbidden"}}, "x", allow_placeholder=False),
          "not schema enforced")
    check(validate_contract_value("ab", {"type": "string", "pattern": "^a+$"}, "x", allow_placeholder=False),
          "pattern enforced")
    check(validate_contract_value([1, 1], {"type": "array", "uniqueItems": True}, "x", allow_placeholder=False),
          "uniqueItems enforced")
    check(validate_contract_value({"known": 1, "extra": 2},
                                  {"type": "object", "properties": {"known": {"type": "integer"}},
                                   "additionalProperties": False}, "x", allow_placeholder=False),
          "additionalProperties enforced")
    check(not validate_contract_value(1.5, {"type": "number", "minimum": 1, "maximum": 2, "multipleOf": 0.5},
                                       "x", allow_placeholder=False), "numeric constraints valid")
    empty_coverage = build_coverage({"case_id": "empty", "items": [], "field_notes": {"items": ["N0001"]}},
                                    [{"note_id": "N0001"}], [], ["items"])
    check(empty_coverage["answer_item_count"] == 1 and empty_coverage["field_inherited_item_count"] == 1,
          "Empty not-reported array remains visible in coverage review")
    object_coverage = build_coverage(
        {"case_id": "object", "answer": {"statement": "x", "evidence_ids": ["E0001"]}},
        [], [{"evidence_id": "E0001"}], ["answer"])
    check(object_coverage["unlinked_item_count"] == 0
          and object_coverage["field_inherited_item_count"] == 1
          and object_coverage["items"][0]["field_evidence_ids"] == ["E0001"],
          "Object-root evidence is field-linked, not unlinked")
    boolean_contract = {"type": "object", "properties": {"flag": {"type": "boolean"}}, "required": ["flag"]}
    check(placeholder_for_contract(boolean_contract, "flag") is None, "Boolean placeholder is None, not a real false answer")
    check(not validate_contract_value(False, {"type": "boolean"}, "flag", allow_placeholder=False),
          "Explicit false remains a valid boolean answer")
    circular = {"allOf": [{"type": "object"}]}
    circular["allOf"].append(circular)
    try:
        contract_fields(circular)
    except ValueError as error:
        check("Circular allOf" in str(error), "Circular allOf is rejected explicitly")
    else:
        raise AssertionError("Circular allOf was not rejected")

    with tempfile.TemporaryDirectory(prefix="literature-skill-selftest-") as temporary:
        root = Path(temporary)
        input_dir, output, extracted = root / "input", root / "output", root / "extracted" / "S001"
        input_dir.mkdir(parents=True)
        material = input_dir / "paper.md"
        material.write_text(
            "1 Introduction\n\nWe ask whether a synthetic marker identifies group membership.\n\n"
            "3 Results\n\nThe marker was present in 6 of 12 records.\n\nNo causal test was performed.\n",
            encoding="utf-8",
        )
        case_path = input_dir / "case.json"
        task_path = input_dir / "task.md"
        dump(case_path, {"case_id": "selftest-001", "materials": [{"path": "paper.md"}],
                         "output_contract": {"fields": {
                             "research_question": {"type": "string"},
                             "main_findings": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                             "limitations": {"type": "string"}}}})
        task_path.write_text("Extract question, findings, and limitations with evidence.", encoding="utf-8")
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(case_path),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(output), "--work", str(root)])
        invoke([sys.executable, str(SCRIPT_DIR / "extract_text.py"), str(material),
                "--doc-id", "S001", "--output", str(extracted)])
        read_result = invoke([sys.executable, str(SCRIPT_DIR / "read_source.py"), "--extracted", str(extracted),
                              "--block", "S001:p0001:b0002", "--context", "1", "--json", "--max-chars", "4000"])
        check(json.loads(read_result.stdout)["returned_blocks"] == 3, "Contextual source reading")
        draft_path = root / "section-draft.json"
        invoke([sys.executable, str(SCRIPT_DIR / "prepare_sections.py"), "--case", str(case_path),
                "--extracted", str(extracted), "--output", str(draft_path)])
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        check(draft["case_id"] == "selftest-001" and len(draft["sections"]) == 2 and draft["review_required"],
              "Review-required section draft")

        notes = [
            {"type": "task_answer", "title": "Question and finding", "claim_status": "supported",
             "content": {"question": "Synthetic group identification", "finding": "6 of 12"},
             "section_path": ["1 Introduction", "3 Results"], "contract_fields": ["research_question", "main_findings"],
             "answer_paths": ["main_findings[0]"],
             "evidence": [
                 {"source_id": "S001", "block_id": "S001:p0001:b0002",
                  "quote": "We ask whether a synthetic marker identifies group membership.", "kind": "paragraph"},
                 {"source_id": "S001", "block_id": "S001:p0001:b0004",
                  "quote": "The marker was present in 6 of 12 records.", "kind": "paragraph"}]},
            {"type": "limitation", "title": "No causal test", "claim_status": "supported",
             "content": "No causal test was performed.", "section_path": ["3 Results"],
             "contract_fields": ["limitations"], "evidence": [
                 {"source_id": "S001", "block_id": "S001:p0001:b0005",
                  "quote": "No causal test was performed.", "kind": "paragraph"}]},
        ]
        for index, note in enumerate(notes, 1):
            path = root / f"note{index}.json"
            dump(path, note)
            invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(case_path),
                    "--output", str(output), "--input", str(path), "--extracted", str(extracted)])
        bad_path_note = root / "bad-path-note.json"
        dump(bad_path_note, {"type": "task_answer", "title": "Bad path", "content": "Synthetic",
                             "claim_status": "uncertain", "section_path": [],
                             "answer_paths": ["undeclared[0]"], "evidence": []})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(case_path),
                "--output", str(output), "--input", str(bad_path_note), "--extracted", str(extracted)], expected=2)
        dump(output / "section_map.json", {"case_id": "selftest-001", "sections": [
            {"section_id": "SEC01", "title": "1 Introduction", "section_path": ["1 Introduction"],
             "start_physical_page": 1, "end_physical_page": 1, "source_block_id": "S001:p0001:b0001",
             "summary_note_ids": ["N0001"]},
            {"section_id": "SEC02", "title": "3 Results", "section_path": ["3 Results"],
             "start_physical_page": 1, "end_physical_page": 1, "source_block_id": "S001:p0001:b0003",
             "summary_note_ids": ["N0001", "N0002"]}], "page_label_map": [], "reading_order_notes": []})
        answers = root / "answers.json"
        dump(answers, {"research_question": "Synthetic group identification",
                       "main_findings": ["Marker present in 6 of 12 records."],
                       "limitations": "No causal test was performed."})
        invoke([sys.executable, str(SCRIPT_DIR / "save_answers.py"), "--case", str(case_path),
                "--output", str(output), "--answers", str(answers)])
        checkpoint_result = json.loads((output / "result.json").read_text(encoding="utf-8"))
        check(checkpoint_result["status"] == "partial" and checkpoint_result["research_question"],
              "Lightweight answer checkpoint")
        check(not json.loads((output / "validation_report.json").read_text(encoding="utf-8"))["ok"],
              "Checkpoint invalidates stale validation")
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(case_path),
                "--output", str(output), "--answers", str(answers), "--status", "success",
                "--extracted", str(extracted)])
        report = json.loads((output / "validation_report.json").read_text(encoding="utf-8"))
        check(report["ok"] and report["metrics"]["valid_evidence_count"] == 3, "Successful final validation")
        coverage = json.loads((output / "answer_coverage.json").read_text(encoding="utf-8"))
        check(coverage["answer_item_count"] == 3 and coverage["field_inherited_item_count"] == 2
              and coverage["item_mapped_note_count"] == 1 and coverage["unlinked_item_count"] == 0
              and not coverage["unresolved_answer_paths"], "Answer-item coverage map")
        stale_coverage = root / "stale-coverage"
        shutil.copytree(output, stale_coverage)
        coverage["items"][0]["field_note_ids"] = []
        dump(stale_coverage / "answer_coverage.json", coverage)
        invoke([sys.executable, str(SCRIPT_DIR / "validate_output.py"), "--case", str(case_path),
                "--output", str(stale_coverage), "--extracted", str(extracted), "--final"], expected=1)
        check(any("answer_coverage.json is stale" in error for error in
                  json.loads((stale_coverage / "validation_report.json").read_text(encoding="utf-8"))["errors"]),
              "Stale answer coverage rejection")

        # Failed and non-final runs are not accepted as valid comparison baselines.
        baseline = root / "baseline"
        shutil.copytree(output, baseline)
        comparison = root / "comparison.json"
        invoke([sys.executable, str(SCRIPT_DIR / "compare_outputs.py"), "--baseline", str(baseline),
                "--enhanced", str(output), "--destination", str(comparison)])
        bad_baseline = json.loads((baseline / "validation_report.json").read_text(encoding="utf-8"))
        bad_baseline["final_check"] = False
        dump(baseline / "validation_report.json", bad_baseline)
        invoke([sys.executable, str(SCRIPT_DIR / "compare_outputs.py"), "--baseline", str(baseline),
                "--enhanced", str(output), "--destination", str(comparison)], expected=2)

        # Malformed nullable fields produce a validation error, not an exception or stale pass.
        note_rows = [json.loads(line) for line in (output / "notes.jsonl").read_text(encoding="utf-8").splitlines()]
        note_rows[0]["evidence_ids"] = None
        (output / "notes.jsonl").write_text("".join(json.dumps(row) + "\n" for row in note_rows), encoding="utf-8")
        invoke([sys.executable, str(SCRIPT_DIR / "validate_output.py"), "--case", str(case_path),
                "--output", str(output), "--extracted", str(extracted), "--final"], expected=1)
        report = json.loads((output / "validation_report.json").read_text(encoding="utf-8"))
        check(any("evidence_ids must be an array" in error for error in report["errors"]), "Malformed note rejection")

        # Missing material remains a structurally valid, honest blocked deliverable.
        blocked_in, blocked_out = root / "blocked-input", root / "blocked-output"
        blocked_in.mkdir()
        blocked_case = blocked_in / "case.json"
        dump(blocked_case, {"case_id": "blocked-001", "materials": [{"path": "absent.pdf"}],
                            "output_contract": {"fields": {"title": {"type": "string"}}}})
        (blocked_in / "task.md").write_text("Read the absent material.", encoding="utf-8")
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(blocked_case),
                "--task", str(blocked_in / "task.md"), "--input-dir", str(blocked_in),
                "--output", str(blocked_out), "--work", str(root)], expected=2)
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(blocked_case),
                "--output", str(blocked_out), "--status", "blocked"])
        check(json.loads((blocked_out / "validation_report.json").read_text(encoding="utf-8"))["ok"], "Blocked final output")

        # Reserved names belong to the contract; audit state remains in run_metadata.
        reserved_case = root / "reserved.json"
        dump(reserved_case, {"case_id": "reserved-001", "output_contract": {"fields": {
            "case_id": {"type": "string"}, "status": {"type": "string"}, "title": {"type": "string"}}}})
        reserved_out = root / "reserved-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(reserved_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(reserved_out), "--work", str(root)])
        reserved = json.loads((reserved_out / "result.json").read_text(encoding="utf-8"))
        check(reserved["case_id"] == "reserved-001" and reserved["status"] is None, "Reserved fields")
        check(reserved["run_metadata"]["status"] == "partial", "Audit status")
        resumed = invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(reserved_case),
                          "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(reserved_out), "--work", str(root)])
        check(json.loads(resumed.stdout)["resumed"], "Non-destructive resume")
        original_task = task_path.read_text(encoding="utf-8")
        try:
            task_path.write_text(original_task + "\nChanged task.", encoding="utf-8")
            invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(reserved_case),
                    "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(reserved_out),
                    "--work", str(root)], expected=2)
            reserved_answers = root / "reserved-answers.json"
            dump(reserved_answers, {"title": "Changed", "status": "partial"})
            invoke([sys.executable, str(SCRIPT_DIR / "save_answers.py"), "--case", str(reserved_case),
                    "--output", str(reserved_out), "--answers", str(reserved_answers)], expected=2)
        finally:
            task_path.write_text(original_task, encoding="utf-8")
        resumed_after_restore = invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(reserved_case),
                                        "--task", str(task_path), "--input-dir", str(input_dir),
                                        "--output", str(reserved_out), "--work", str(root)])
        check(json.loads(resumed_after_restore.stdout)["resumed"], "Input hash change detection")

        # A contract field named run_metadata uses a separate audit sidecar key.
        audit_collision = root / "audit-collision.json"
        dump(audit_collision, {"case_id": "audit-collision", "materials": [{"path": "paper.md"}],
                               "output_contract": {"fields": {"run_metadata": {"type": "object"},
                                                              "status": {"type": "string"}}}})
        collision_out = root / "collision-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(audit_collision),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(collision_out), "--work", str(root)])
        collision = json.loads((collision_out / "result.json").read_text(encoding="utf-8"))
        check(collision["run_metadata"] == {} and collision["_literature_audit"]["status"] == "partial",
              "run_metadata contract collision")
        metadata_case = root / "metadata-case.json"
        dump(metadata_case, {"case_id": "metadata-case", "output_contract": {"fields": {"paper": "string"}}})
        metadata_out = root / "metadata-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(metadata_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(metadata_out), "--work", str(root)])
        metadata_result = json.loads((metadata_out / "result.json").read_text(encoding="utf-8"))
        check(metadata_result["status"] == "partial" and metadata_result["sources"][0]["file_name"] == "paper.md",
              "Contract metadata is not a material path")

        # Wrong empty-container types are rejected even for blocked/partial outputs.
        wrong_case = root / "wrong-type.json"
        dump(wrong_case, {"case_id": "wrong-type", "materials": [{"path": "paper.md"}],
                          "output_contract": {"fields": {"answer": {"type": "string"}}}})
        wrong_out = root / "wrong-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(wrong_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(wrong_out), "--work", str(root)])
        wrong_answers = root / "wrong-answers.json"
        dump(wrong_answers, {"answer": []})
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(wrong_case),
                "--output", str(wrong_out), "--answers", str(wrong_answers), "--status", "blocked",
                "--extracted", str(extracted)], expected=1)

        # Explicitly nullable answers may be null when linked to a scoped not_reported note.
        nullable_case = root / "nullable.json"
        dump(nullable_case, {"case_id": "nullable", "materials": [{"path": "paper.md"}],
                             "output_contract": {"fields": {"answer": {"type": ["string", "null"]}}}})
        nullable_out = root / "nullable-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(nullable_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(nullable_out), "--work", str(root)])
        nullable_note = root / "nullable-note.json"
        dump(nullable_note, {"type": "task_answer", "title": "Answer not reported", "content": "Not reported",
                             "claim_status": "not_reported", "search_scope": "All extracted paragraphs",
                             "section_path": [], "contract_fields": ["answer"], "evidence": []})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(nullable_case),
                "--output", str(nullable_out), "--input", str(nullable_note), "--extracted", str(extracted)])
        nullable_answers = root / "nullable-answers.json"
        dump(nullable_answers, {"answer": None})
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(nullable_case),
                "--output", str(nullable_out), "--answers", str(nullable_answers), "--status", "success",
                "--extracted", str(extracted)])

        # Optional nonnullable schema fields are omitted, not filled with fake null answers.
        optional_case = root / "optional.json"
        dump(optional_case, {"case_id": "optional", "materials": [{"path": "paper.md"}],
                             "output_contract": {"type": "object", "properties": {
                                 "answer": {"type": "string"}, "detail": {"type": "string"}}, "required": ["answer"]}})
        optional_out = root / "optional-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(optional_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(optional_out), "--work", str(root)])
        optional_note = root / "optional-note.json"
        dump(optional_note, {"type": "task_answer", "title": "Required answer", "content": "Synthetic answer",
                             "claim_status": "supported", "section_path": ["1 Introduction"],
                             "contract_fields": ["answer"], "evidence": [{
                                 "source_id": "S001", "block_id": "S001:p0001:b0002",
                                 "quote": "We ask whether a synthetic marker identifies group membership."}]})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(optional_case),
                "--output", str(optional_out), "--input", str(optional_note), "--extracted", str(extracted)])
        optional_answers = root / "optional-answers.json"
        dump(optional_answers, {"answer": "Synthetic group identification"})
        checkpoint_optional = root / "optional-checkpoint.json"
        dump(checkpoint_optional, {"answer": "Synthetic group identification", "detail": "Temporary checkpoint value"})
        invoke([sys.executable, str(SCRIPT_DIR / "save_answers.py"), "--case", str(optional_case),
                "--output", str(optional_out), "--answers", str(checkpoint_optional)])
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(optional_case),
                "--output", str(optional_out), "--answers", str(optional_answers), "--status", "success",
                "--extracted", str(extracted)])
        optional_result = json.loads((optional_out / "result.json").read_text(encoding="utf-8"))
        check("answer" in optional_result and "detail" not in optional_result, "Optional field omission")

        # Unanswered required booleans fail; an explicitly supplied false answer succeeds.
        boolean_case = root / "boolean.json"
        dump(boolean_case, {"case_id": "boolean", "materials": [{"path": "paper.md"}],
                            "output_contract": {"type": "object", "properties": {"flag": {"type": "boolean"}},
                                                "required": ["flag"]}})
        boolean_out = root / "boolean-output"
        invoke([sys.executable, str(SCRIPT_DIR / "scaffold_case.py"), "--case", str(boolean_case),
                "--task", str(task_path), "--input-dir", str(input_dir), "--output", str(boolean_out), "--work", str(root)])
        boolean_note = root / "boolean-note.json"
        dump(boolean_note, {"type": "verification", "title": "Boolean answer", "content": "Explicitly false",
                            "claim_status": "supported", "section_path": ["1 Introduction"],
                            "contract_fields": ["flag"], "evidence": [{
                                "source_id": "S001", "block_id": "S001:p0001:b0002",
                                "quote": "We ask whether a synthetic marker identifies group membership."}]})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(boolean_case),
                "--output", str(boolean_out), "--input", str(boolean_note), "--extracted", str(extracted)])
        empty_answers = root / "empty-answers.json"
        dump(empty_answers, {})
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(boolean_case),
                "--output", str(boolean_out), "--answers", str(empty_answers), "--status", "success",
                "--extracted", str(extracted)], expected=1)
        false_answers = root / "false-answers.json"
        dump(false_answers, {"flag": False})
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(boolean_case),
                "--output", str(boolean_out), "--answers", str(false_answers), "--status", "success",
                "--extracted", str(extracted)])
        check(json.loads((boolean_out / "result.json").read_text(encoding="utf-8"))["flag"] is False,
              "Unanswered boolean rejected and explicit false accepted")

        # Unresolved extraction pages need visual evidence or affected_pages documentation.
        unresolved_extract = root / "unresolved-extract"
        shutil.copytree(extracted, unresolved_extract)
        document = json.loads((unresolved_extract / "document.json").read_text(encoding="utf-8"))
        document["status"] = "partial"
        document["unresolved_low_text_pages"] = [1]
        dump(unresolved_extract / "document.json", document)
        invoke([sys.executable, str(SCRIPT_DIR / "validate_output.py"), "--case", str(case_path),
                "--output", str(baseline), "--extracted", str(unresolved_extract), "--final", "--require-success"], expected=1)
        unresolved_report = json.loads((baseline / "validation_report.json").read_text(encoding="utf-8"))
        check(any("unread S001 page 1" in error for error in unresolved_report["errors"]), "Unread page success rejection")
        ocr_ok_extract = root / "ocr-ok-extract"
        shutil.copytree(extracted, ocr_ok_extract)
        ocr_doc = json.loads((ocr_ok_extract / "document.json").read_text(encoding="utf-8"))
        ocr_doc["status"] = "partial"
        ocr_doc["ocr_pages_not_processed"] = [1]
        ocr_doc["unresolved_low_text_pages"] = []
        dump(ocr_ok_extract / "document.json", ocr_doc)
        invoke([sys.executable, str(SCRIPT_DIR / "render_notes.py"), "--case", str(case_path), "--output", str(baseline)])
        invoke([sys.executable, str(SCRIPT_DIR / "validate_output.py"), "--case", str(case_path),
                "--output", str(baseline), "--extracted", str(ocr_ok_extract), "--final", "--require-success"])
        blocked_extract = root / "blocked-extract"
        shutil.copytree(extracted, blocked_extract)
        blocked_doc = json.loads((blocked_extract / "document.json").read_text(encoding="utf-8"))
        blocked_doc["status"] = "blocked"
        blocked_doc["page_count"] = 0
        dump(blocked_extract / "document.json", blocked_doc)
        (blocked_extract / "pages.jsonl").write_text("", encoding="utf-8")
        (blocked_extract / "blocks.jsonl").write_text("", encoding="utf-8")
        invoke([sys.executable, str(SCRIPT_DIR / "validate_output.py"), "--case", str(case_path),
                "--output", str(baseline), "--extracted", str(blocked_extract), "--final", "--require-success"], expected=1)
        blocked_report = json.loads((baseline / "validation_report.json").read_text(encoding="utf-8"))
        check(any("blocked or zero-page" in error for error in blocked_report["errors"]), "Blocked source success rejection")

        # Invalid visual block IDs and duplicated conflict anchors fail at registration.
        visual_note = root / "visual.json"
        dump(visual_note, {"type": "task_answer", "title": "Visual", "content": "Synthetic visual observation",
                           "claim_status": "supported", "section_path": [], "evidence": [
                               {"source_id": "S001", "physical_page": 1, "block_id": "NOT-A-BLOCK", "quote": "",
                                "visual_verified": True, "kind": "figure"}]})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(case_path),
                "--output", str(baseline), "--input", str(visual_note), "--extracted", str(extracted)], expected=2)
        conflict_note = root / "conflict.json"
        duplicate_evidence = {"source_id": "S001", "block_id": "S001:p0001:b0002",
                              "quote": "We ask whether a synthetic marker identifies group membership.", "kind": "paragraph"}
        dump(conflict_note, {"type": "task_answer", "title": "Conflict", "content": "Synthetic conflict",
                             "claim_status": "conflicting", "section_path": [],
                             "evidence": [duplicate_evidence, duplicate_evidence]})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(case_path),
                "--output", str(baseline), "--input", str(conflict_note), "--extracted", str(extracted)], expected=2)
        distinct_visual = root / "distinct-visual.json"
        dump(distinct_visual, {"type": "task_answer", "title": "Two figures", "content": "Synthetic visual conflict",
                               "claim_status": "conflicting", "section_path": [], "evidence": [
                                   {"source_id": "S001", "physical_page": 1, "quote": "", "visual_verified": True,
                                    "kind": "figure", "figure_table_equation_label": "Fig. 1", "bbox": [0, 0, 10, 10]},
                                   {"source_id": "S001", "physical_page": 1, "quote": "", "visual_verified": True,
                                    "kind": "figure", "figure_table_equation_label": "Fig. 2", "bbox": [0, 20, 10, 30]}]})
        invoke([sys.executable, str(SCRIPT_DIR / "record_note.py"), "--case", str(case_path),
                "--output", str(baseline), "--input", str(distinct_visual), "--extracted", str(extracted)])
        registered_evidence = [json.loads(line) for line in (baseline / "evidence.jsonl").read_text(encoding="utf-8").splitlines()]
        check(registered_evidence[-1]["locator"]["bbox"] == [0, 20, 10, 30], "Visual bbox preservation")

        # A render failure must invalidate, not preserve, an earlier passing report.
        stale = root / "stale"
        shutil.copytree(output, stale)  # output currently has a malformed-note failure report
        shutil.copytree(baseline, stale, dirs_exist_ok=True)
        (stale / "notes.jsonl").write_text("{not-json}\n", encoding="utf-8")
        invoke([sys.executable, str(SCRIPT_DIR / "finalize_case.py"), "--case", str(case_path),
                "--output", str(stale), "--status", "partial", "--extracted", str(extracted)], expected=1)
        stale_report = json.loads((stale / "validation_report.json").read_text(encoding="utf-8"))
        check(not stale_report["ok"] and stale_report["errors"] != ["Output changed; validation has not been rerun"],
              "Stale report invalidation")

    print("PASS: contract, text extraction, evidence, finalization, comparison, blocked, and resume tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
