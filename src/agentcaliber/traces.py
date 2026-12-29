from datetime import datetime
from pathlib import Path

from .io import read_lines, schema, validate_schema


def import_trace(path: Path, run_id: str | None = None) -> list[dict]:
    events = read_lines(path)
    definition = schema("trace")
    identifiers = set()
    for event in events:
        validate_schema(event, definition)
        datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        if event["event_id"] in identifiers:
            raise ValueError("Duplicate trace event ID")
        if run_id is not None and run_id != event["run_id"]:
            raise ValueError("Trace event run ID does not match")
        identifiers.add(event["event_id"])
    return events
