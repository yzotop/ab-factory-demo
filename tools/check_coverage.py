#!/usr/bin/env python3
"""Audit contract evidence without reading labels, agent runs or policy defaults."""

import argparse
import csv
import json
import math
from collections import Counter
from itertools import product
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "40_ab_factory" / "vk-style"


def names(values, field):
    if (not isinstance(values, list)
            or any(not isinstance(v, str) or not v.strip() for v in values)
            or len(values) != len(set(values))):
        raise ValueError(f"invalid or duplicate {field}")
    return values


def check_case(folder):
    """Return cell-level findings for one generated case, including unreadable inputs."""
    try:
        contract = json.loads((folder / "contract.json").read_text(encoding="utf-8"))
        if contract["case_id"] != folder.name:
            raise ValueError("contract case_id differs from directory")
        variants = names(contract["variants"], "variants")
        segments = names(contract.get("segments", []), "segments")
        if "control" not in variants or len(variants) < 2 or "all" in segments:
            raise ValueError("expected control, treatment(s) and optional named segments")
        if not isinstance(contract["guardrails"], list):
            raise ValueError("guardrails must be a list")
        primary = contract["primary_metric"]["name"]
        guards = [item["name"] for item in contract["guardrails"]]
        names([primary, *guards], "metrics")
        with (folder / "data.csv").open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, strict=True)
            headers = names(reader.fieldnames, "headers")
            if not {"case_id", "variant", "segment"} <= set(headers):
                raise ValueError("missing case_id, variant or segment")
            rows = list(reader)
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        return [{"issue": "invalid_input", "detail": str(exc)}]

    issues = []
    expected = set(product(["all", *segments], variants))
    seen = set()
    for row in rows:
        key = row["segment"], row["variant"]
        where = dict(segment=key[0], variant=key[1])
        if None in row or None in row.values():
            issues.append(dict(where, issue="row_width"))
        if row["case_id"] != folder.name:
            issues.append(dict(where, issue="wrong_case_id"))
        if key not in expected or key in seen:
            issues.append(dict(where, issue="duplicate_row" if key in seen else "unexpected_row"))
            continue
        seen.add(key)
        fields = {"n_users": "sample", primary: "primary"}
        fields.update(dict.fromkeys(guards, "guardrail"))
        if key[1] != "control":
            fields[primary + "_effect_relative"] = "effect"
            fields[primary + "_p_value"] = "p_value"
        for column, role in fields.items():
            raw = row.get(column)
            if column not in headers:
                issue = "missing_column"
            elif not raw or not raw.strip():
                issue = "empty_value"
            else:
                try:
                    value = float(raw)
                except ValueError:
                    value = math.nan
                if not math.isfinite(value):
                    issue = "invalid_number"
                elif role == "sample" and (value <= 0 or not value.is_integer()):
                    issue = "invalid_sample"
                elif role == "p_value" and not 0 <= value <= 1:
                    issue = "invalid_probability"
                else:
                    continue
            issues.append(dict(where, role=role, column=column, issue=issue))
    for segment, variant in sorted(expected - seen):
        issues.append(dict(segment=segment, variant=variant, issue="missing_row"))
    return issues


def audit(root):
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    folders = [root] if (root / "contract.json").exists() else sorted(
        p for p in root.glob("case_*") if p.is_dir())
    if not folders:
        raise ValueError(f"no case directories in {root}")
    failures = {}
    gaps = Counter()
    for folder in folders:
        issues = check_case(folder)
        if issues:
            failures[folder.name] = issues
            gaps.update({i["column"] for i in issues if i.get("role") == "guardrail"})
    return dict(version=1, root=root.name, cases=len(folders), incomplete=len(failures),
                guardrail_cases=dict(gaps), findings=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=BASE / "cases_mvp_v2")
    parser.add_argument("--json", action="store_true", help="include every affected row and column")
    args = parser.parse_args()
    try:
        result = audit(args.root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"{result['root']}: {result['incomplete']}/{result['cases']} incomplete")
        print("Guardrails (cases):", json.dumps(result["guardrail_cases"], sort_keys=True))
        for case, findings in list(result["findings"].items())[:3]:
            print(case, findings[0])
    return int(bool(result["incomplete"]))


if __name__ == "__main__":
    raise SystemExit(main())
