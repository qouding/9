#!/usr/bin/env python3
"""Check Skill packaging and documentation consistency without submitting anything."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

LIMITS = {"files": 50, "bytes_each": 500_000, "bytes_total": 2_000_000}
REQUIRED = [
    "SKILL.md", "README.md", "scripts/common.py", "scripts/scaffold_case.py",
    "scripts/extract_pdf.py", "scripts/extract_text.py", "scripts/search_source.py",
    "scripts/read_source.py", "scripts/record_note.py", "scripts/save_answers.py",
    "scripts/prepare_sections.py", "scripts/render_notes.py", "scripts/search_notes.py",
    "scripts/finalize_case.py", "scripts/validate_output.py", "scripts/coverage_report.py",
    "scripts/compare_outputs.py", "scripts/self_test.py", "scripts/preflight.py",
    "references/minimal_example.md",
]
FORBIDDEN_PREPARED_OUTPUTS = {"result.json", "notes.jsonl", "evidence.jsonl", "answer_coverage.json"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--run-tests", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    errors: list[str] = []
    paths = list(root.rglob("*"))
    files = [path for path in paths if path.is_file()]
    for path in paths:
        if path.is_symlink():
            errors.append(f"Symlink is not allowed: {path.relative_to(root)}")
    if len(files) > LIMITS["files"]:
        errors.append(f"Too many resource files: {len(files)}")
    total = 0
    for path in files:
        size = path.stat().st_size
        total += size
        relative = path.relative_to(root)
        if size > LIMITS["bytes_each"]:
            errors.append(f"Resource exceeds 500 KB: {relative}")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError) as error:
            errors.append(f"Resource is not readable UTF-8 text: {relative}: {error}")
            continue
        if path.suffix == ".py":
            try:
                compile(text, str(path), "exec")
            except SyntaxError as error:
                errors.append(f"Python syntax error: {relative}: {error}")
        if path.name in FORBIDDEN_PREPARED_OUTPUTS:
            errors.append(f"Prepared runtime output is not a Skill resource: {relative}")
        if any(part == "__pycache__" for part in relative.parts) or path.suffix == ".pyc":
            errors.append(f"Cache artifact must be removed: {relative}")
    if total > LIMITS["bytes_total"]:
        errors.append(f"Resources exceed 2 MB: {total}")
    for name in REQUIRED:
        if not (root / name).is_file():
            errors.append(f"Missing required resource: {name}")
    skill_path = root / "SKILL.md"
    if skill_path.is_file():
        skill_text = skill_path.read_text(encoding="utf-8")
        if not skill_text.startswith("---\n") or "\n---\n" not in skill_text[4:]:
            errors.append("SKILL.md lacks YAML frontmatter delimiters")
        else:
            frontmatter = skill_text.split("---", 2)[1]
            if not re.search(r"^name:\s*\S+", frontmatter, re.MULTILINE):
                errors.append("SKILL.md frontmatter lacks name")
            if not re.search(r"^description:\s*(?:\S+|>-)", frontmatter, re.MULTILINE):
                errors.append("SKILL.md frontmatter lacks description")
        for script in sorted(set(re.findall(r"/skills/weekly-skill/scripts/([A-Za-z0-9_-]+\.py)", skill_text))):
            if not (root / "scripts" / script).is_file():
                errors.append(f"SKILL.md references missing script: {script}")
    github = root / "GITHUB_URL.txt"
    if github.is_file():
        lines = github.read_text(encoding="utf-8").splitlines()
        if not lines or not re.match(r"^https://github\.com/[^\s]+", lines[0]):
            errors.append("GITHUB_URL.txt first line must be an HTTPS GitHub link")
        if len(lines) > 2:
            errors.append("GITHUB_URL.txt accepts at most a link and one relative file path")
        if len(lines) == 2:
            relative = Path(lines[1])
            if relative.is_absolute() or ".." in relative.parts:
                errors.append("GITHUB_URL.txt second line must be a safe relative path")
            elif not (root / relative).is_file():
                errors.append("GITHUB_URL.txt second line does not resolve to an existing file")
    else:
        errors.append("Missing GITHUB_URL.txt")
    tests = None
    if args.run_tests and not errors:
        completed = subprocess.run([sys.executable, str(root / "scripts" / "self_test.py")],
                                   capture_output=True, text=True, check=False, timeout=120,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        tests = {"returncode": completed.returncode, "stdout": completed.stdout.strip()}
        if completed.returncode != 0:
            errors.append("self_test.py failed")
    print(json.dumps({"ok": not errors, "root": str(root), "files": len(files),
                      "total_bytes": total, "limits": LIMITS, "errors": errors,
                      "tests": tests, "submitted": False}, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
