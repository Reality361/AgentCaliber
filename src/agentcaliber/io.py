from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path, PureWindowsPath
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

MAX_DOCUMENT = 8 * 1024 * 1024
LINK_FLAG = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)


def utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("JSON numbers must be finite")
    return result


def parse_json(value: str | bytes) -> Any:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return json.loads(value, object_pairs_hook=unique_object,
                      parse_float=finite_float, parse_constant=finite_float)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bounded_read(path: Path, limit: int = MAX_DOCUMENT) -> bytes:
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"File exceeds the {limit}-byte limit: {path.name}")
    return data


def read_json(path: Path) -> Any:
    return parse_json(bounded_read(path))


def write_json(path: Path, value: Any) -> None:
    data = json.dumps(value, indent=2, ensure_ascii=True, sort_keys=True,
                      allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(data)


def append_json(path: Path, value: Any) -> None:
    with path.open("ab") as handle:
        handle.write(canonical(value) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_lines(path: Path, *, limit: int = MAX_DOCUMENT) -> list:
    data = bounded_read(path, limit)
    return [parse_json(line) for line in data.splitlines() if line.strip()]


def safe_name(value: str) -> str:
    windows_path = PureWindowsPath(value)
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", value)
            or windows_path.is_reserved() or value.endswith(".")):
        raise ValueError(f"Unsafe portable name: {value!r}")
    return value


def portable_parts(value: str) -> list[str]:
    parts = value.split("/")
    for part in parts:
        safe_name(part)
    return parts


def checked_path(root: Path, relative: str) -> Path:
    path = root
    for part in portable_parts(relative):
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & LINK_FLAG:
            raise ValueError("Links and junctions are not supported in evidence paths")
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Evidence must be a regular file with a single link")
    return path


def schema(name: str) -> dict:
    return parse_json(files("agentcaliber").joinpath("schemas", name + ".json").read_bytes())


def validate_schema(document: Any, definition: dict) -> None:
    try:
        Draft202012Validator(definition).validate(document)
    except ValidationError as exc:
        field = ".".join(str(item) for item in exc.absolute_path) or "<root>"
        raise ValueError(f"{field}: {exc.message}") from exc


def external_versions(definition: Any) -> bool:
    """Reject references that could trigger external retrieval or dynamic resolution."""
    if isinstance(definition, dict):
        for key, value in definition.items():
            if key in {"$ref", "$dynamicRef", "$recursiveRef", "$id", "$schema", "$vocabulary"}:
                return True
            if external_versions(value):
                return True
    if isinstance(definition, list):
        return any(external_versions(item) for item in definition)
    return False
