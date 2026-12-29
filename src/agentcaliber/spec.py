from __future__ import annotations

from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .io import external_versions, portable_parts, read_json, safe_name, schema, validate_schema


def validate(document: dict) -> dict:
    validate_schema(document, schema("experiment"))
    if sum(item["role"] == "baseline" for item in document["conditions"]) != 1:
        raise ValueError("Exactly one baseline condition is required")
    if not any(item["role"] == "treatment" for item in document["conditions"]):
        raise ValueError("At least one treatment condition is required")
    for group in [document["tasks"], document["conditions"],
                  *(task["checks"] for task in document["tasks"])]:
        names = [safe_name(item["id"]) for item in group]
        if len(set(names)) != len(names):
            raise ValueError("Duplicate identifiers in an experiment group")
    safe_name(document["id"])
    execution = document["execution"]
    if len(document["tasks"]) * len(document["conditions"]) * execution["trials"] > 10000:
        raise ValueError("Experiment exceeds 10,000 planned trials")
    for condition in document["conditions"]:
        adapter = condition["adapter"]
        kind, mode = adapter["kind"], adapter["mode"]
        valid = {
            "reference": {"reference"},
            "subprocess": {"simulated", "component", "live"},
            "skillrouter": {"component"},
            "skillcontract": {"component"},
        }
        if mode not in valid[kind]:
            raise ValueError(f"Incompatible mode {mode} for {kind}")
        if kind == "reference" and "strategy" not in adapter:
            raise ValueError("Reference conditions require a strategy")
        if kind == "subprocess" and not all(field in adapter for field in ("argv", "artifacts")):
            raise ValueError("Subprocess conditions require argv and artifacts")
        if kind != "subprocess" and any(field in adapter for field in ("argv", "env", "artifacts")):
            raise ValueError("argv, env and artifacts are subprocess-only options")
        if kind != "reference" and "strategy" in adapter:
            raise ValueError("strategy is a reference-only option")
        paths = [path.casefold() for path in adapter.get("artifacts", [])]
        if len(paths) != len(set(paths)):
            raise ValueError("Duplicate artifact paths")
        for path in paths:
            if portable_parts(path)[0] in {"input.json", ".stdout", ".stderr"}:
                raise ValueError("An output cannot overlap a runner-owned file")
    for task in document["tasks"]:
        for check in task["checks"]:
            portable_parts(check["path"])
            kind = check["kind"]
            expected: Any = check.get("expected")
            if kind != "exists" and "expected" not in check:
                raise ValueError(f"{kind} requires an expected value")
            if check.get("pointer") and (not check["pointer"].startswith("/")
                                         or any("~" in token.replace("~0", "").replace("~1", "")
                                                for token in check["pointer"].split("/"))):
                raise ValueError("Invalid JSON pointer")
            if kind == "sha256" and (not isinstance(expected, str) or len(expected) != 64
                                     or any(c not in "0123456789abcdef" for c in expected)):
                raise ValueError("sha256 requires 64 lowercase hex digits")
            if kind in {"retention", "set-equals"} and (
                not isinstance(expected, list) or not expected
                or not all(isinstance(item, str) for item in expected)
                or len(expected) != len(set(expected))
            ):
                raise ValueError(f"{kind} requires a nonempty array of unique strings")
            if kind == "max" and (type(expected) not in {float, int} or expected < 0):
                raise ValueError("max requires a nonnegative number")
            if kind == "schema":
                if external_versions(expected):
                    raise ValueError("Artifact schemas must be self-contained and unreferenced")
                try:
                    Draft202012Validator.check_schema(expected)
                except Exception as exc:
                    raise ValueError(f"Invalid artifact schema: {exc}") from exc
    threshold = document.get("regression", {})
    if any(threshold.get(key, 0) > 1 for key in
           ("max_success_drop", "max_task_drop", "max_category_drop")):
        raise ValueError("Success drop thresholds must be fractions between 0 and 1")
    return document


def load(path: Path) -> dict:
    return validate(read_json(path))
