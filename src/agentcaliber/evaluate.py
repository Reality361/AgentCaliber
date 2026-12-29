from __future__ import annotations

import re
from pathlib import Path

from .io import bounded_read, canonical, checked_path, digest, parse_json, validate_schema

VERSION = "1.0"


def dereference(value, pointer: str):
    if pointer:
        for raw in pointer.split("/")[1:]:
            key = raw.replace("~1", "/").replace("~0", "~")
            if isinstance(value, list):
                if not re.fullmatch(r"0|[1-9][0-9]*", key):
                    raise ValueError("Invalid array index")
                key = int(key)
            value = value[key]
    return value


def grade(root: Path, checks: list[dict], allowed: set[str]) -> list[dict]:
    outcomes = []
    for check in checks:
        path, kind = check["path"], check["kind"]
        score = 0.0
        try:
            if path not in allowed:
                raise ValueError("Artifact was not collected")
            artifact = checked_path(root, path)
            data = bounded_read(artifact)
            expected = check.get("expected")
            if kind == "exists":
                score = 1.0
            elif kind == "sha256":
                score = float(digest(data) == expected)
            else:
                actual = dereference(parse_json(data), check.get("pointer", ""))
                if kind == "equals":
                    score = float(canonical(actual) == canonical(expected))
                elif kind == "contains":
                    score = float(isinstance(actual, (str, dict, list)) and expected in actual)
                elif kind == "max":
                    score = float(type(actual) in (int, float) and actual <= expected)
                elif kind == "set-equals":
                    score = float(isinstance(actual, list) and len(actual) == len(expected)
                                  and set(actual) == set(expected))
                elif kind == "retention" and isinstance(actual, list):
                    score = sum(item in actual for item in expected) / len(expected)
                elif kind == "schema":
                    validate_schema(actual, expected)
                    score = 1.0
            detail = "Criterion satisfied" if score == 1 else "Criterion not satisfied"
        except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError):
            detail = "Artifact, pointer, or structure unavailable or invalid"
        outcomes.append({"id": check["id"], "kind": kind, "path": path, "score": score,
                         "passed": score == 1.0, "detail": detail, "version": VERSION})
    return outcomes
