"""Schema validation for lateralex handoffs, plus --check-refs citation verification.

CLI:
    python -m lateralex.validate --kind output --agent plan --file hop-01.plan.json
    python -m lateralex.validate --kind input  --agent research --file input.json
    python -m lateralex.validate --check-refs --file hop-03.execution.json [--base-dir DIR]

Exit codes: 0 = valid, 1 = schema invalid, 2 = file missing / JSON parse error.
Always prints a single JSON object to stdout: {"valid": bool, "errors": [...]}
(or, for --check-refs, {"valid": bool, "refs": [...]})  -- easy for a dispatcher
(or a human) to consume without scraping prose.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from lateralex.vocab import build_registry, load_schema

REF_LINE_PATTERN = re.compile(r"^(?P<path>.+):(?P<lines>[\d,\-]+)$")


@dataclass
class ValidationResult:
    valid: bool
    errors: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"valid": self.valid, "errors": self.errors}


def validate_against(schema_name: str, data: dict) -> ValidationResult:
    schema = load_schema(schema_name)
    validator = Draft202012Validator(schema, registry=build_registry())
    errors = [
        {"path": "/".join(str(p) for p in e.absolute_path), "message": e.message}
        for e in validator.iter_errors(data)
    ]
    return ValidationResult(valid=not errors, errors=errors)


def validate_output(agent: str, data: dict) -> ValidationResult:
    return validate_against(f"{agent}.output.schema.json", data)


def validate_input(agent: str, data: dict) -> ValidationResult:
    return validate_against(f"{agent}.input.schema.json", data)


def load_json_file(path: Path) -> tuple[dict | None, str | None]:
    """Returns (data, None) on success, or (None, message) on a parse/read failure.

    A parse failure maps to error code E_SCHEMA in the caller -- this is the
    "JSON broken -> route.py stops" path from the human migration procedure.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        return None, f"cannot read {path}: {e}"
    try:
        return json.loads(text), None
    except json.JSONDecodeError as e:
        return None, f"invalid JSON in {path}: {e}"


def _collect_refs(obj, out: list[str]) -> None:
    """Recursively collect every string value under a key literally named 'ref'."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "ref" and isinstance(v, str):
                out.append(v)
            else:
                _collect_refs(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_refs(item, out)


@dataclass
class RefCheckResult:
    valid: bool
    refs: list[dict]

    def to_json(self) -> dict:
        return {"valid": self.valid, "refs": self.refs}


def check_refs(data: dict, base_dir: Path) -> RefCheckResult:
    """Verify every 'ref' string in the payload resolves to a real file:line.

    Refs starting with http:// or https:// are skipped (not offline-checkable;
    marked status="skipped-url"). A ref with no ':line' suffix is checked for
    file existence only. base_dir is deliberately a parameter, not cwd: refs
    like 'expense-app.html:622' point at whatever project the Execution agent
    is actually auditing, which is not necessarily lateralex's own tree.
    """
    refs: list[str] = []
    _collect_refs(data, refs)
    results = []
    all_ok = True
    for ref in refs:
        if ref.startswith("http://") or ref.startswith("https://"):
            results.append({"ref": ref, "status": "skipped-url"})
            continue
        m = REF_LINE_PATTERN.match(ref)
        filepath = m.group("path") if m else ref
        target = base_dir / filepath
        if not target.is_file():
            results.append({"ref": ref, "status": "not-found", "resolved": str(target)})
            all_ok = False
            continue
        if m:
            first_line = int(re.split(r"[,\-]", m.group("lines"))[0])
            line_count = sum(1 for _ in target.open(encoding="utf-8", errors="replace"))
            if first_line > line_count:
                results.append({
                    "ref": ref, "status": "line-out-of-range",
                    "resolved": str(target), "file_lines": line_count,
                })
                all_ok = False
                continue
        results.append({"ref": ref, "status": "ok", "resolved": str(target)})
    return RefCheckResult(all_ok, results)


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["input", "output"])
    parser.add_argument("--agent", choices=["plan", "research", "execution"])
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--check-refs", action="store_true")
    parser.add_argument("--base-dir", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)

    data, err = load_json_file(args.file)
    if err is not None:
        print(json.dumps({"valid": False, "errors": [{"path": "", "message": err, "code": "E_SCHEMA"}]}))
        return 2

    if args.check_refs:
        result = check_refs(data, args.base_dir)
        print(json.dumps(result.to_json(), ensure_ascii=False, indent=2))
        return 0 if result.valid else 1

    if not args.kind or not args.agent:
        parser.error("--kind and --agent are required unless --check-refs is given")

    result = validate_input(args.agent, data) if args.kind == "input" else validate_output(args.agent, data)
    print(json.dumps(result.to_json(), ensure_ascii=False, indent=2))
    return 0 if result.valid else 1


if __name__ == "__main__":
    sys.exit(_main())
