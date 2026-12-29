from __future__ import annotations

import importlib.metadata
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from . import __version__
from .adapters import Blocked, ExecutionError, execute
from .evaluate import VERSION, grade
from .io import (append_json, bounded_read, canonical, checked_path, digest, portable_parts,
                 read_json, read_lines, schema, utc, validate_schema, write_json)
from .spec import validate

METRICS = ("task_success", "quality", "latency_ms", "context_bytes", "context_tokens",
           "input_tokens", "output_tokens", "cached_tokens", "cost_usd", "tool_calls",
           "retry_count", "human_interventions")


def git_revision(path: Path) -> dict | None:
    if not (path / ".git").exists():
        return None
    git = shutil.which("git")
    if git is None:
        return None
    try:
        def output(*args: str) -> str:
            return subprocess.check_output([git, "-C", str(path), *args],
                                           stderr=subprocess.DEVNULL, timeout=5,
                                           encoding="utf-8").strip()
        return {"commit": output("rev-parse", "HEAD"),
                "dirty": bool(output("status", "--porcelain"))}
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def schedule(document: dict):
    rng = random.Random(document["execution"]["seed"])
    conditions = document["conditions"]
    jobs = [(task, trial) for task in document["tasks"]
            for trial in range(document["execution"]["trials"])]
    rng.shuffle(jobs)
    for index, (task, trial) in enumerate(jobs):
        order = conditions[:]
        if document["execution"]["order"] == "randomized":
            rng.shuffle(order)
        else:
            offset = trial % len(order)
            order = order[offset:] + order[:offset]
        for condition in order:
            yield task, trial, condition


def event(run_id: str, kind: str, attributes: dict) -> dict:
    return {"schema_version": "1.0", "event_id": str(uuid4()), "run_id": run_id,
            "timestamp": utc(), "event_type": kind, "span_id": None,
            "parent_span_id": None, "attributes": attributes}


def one_trial(document: dict, task: dict, trial: int, condition: dict,
              out: Path, **options) -> dict:
    run_id = str(uuid4())
    relative = f"evidence/{run_id}"
    saved = out / relative
    saved.mkdir(parents=True)
    trace = f"{relative}/trace.jsonl"
    append_json(out / trace, event(run_id, "trial.started", {"trial": trial}))
    checks, artifacts = [], []
    measured = dict.fromkeys(METRICS)
    sources = dict.fromkeys(METRICS, "unavailable")
    status, reason, detail = "error", None, None
    started = time.perf_counter()
    command = None
    adapter = condition["adapter"]
    try:
        with tempfile.TemporaryDirectory(prefix="agentcaliber-") as temporary:
            root = Path(temporary).resolve()
            write_json(root / "input.json", {
                "task": task["input"],
                "case_id": task["id"],
                "seed": (document["execution"]["seed"] + trial) % (2 ** 32),
            })
            execution = document["execution"]
            started = time.perf_counter()
            observed = execute(adapter, root, execution, **options)
            measured["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
            sources["latency_ms"] = "local_wall_clock"
            command = observed.command
            for key, value in observed.metrics.items():
                measured[key] = value
                sources[key] = ("catalog_token_estimate" if key == "context_tokens"
                                else "canonical_utf8_bytes")
            remaining = execution["max_output_bytes"]
            for path in observed.artifacts:
                try:
                    artifact = checked_path(root, path)
                except FileNotFoundError:
                    continue
                except ValueError as exc:
                    raise ExecutionError("unsafe_artifact", str(exc)) from exc
                try:
                    data = bounded_read(artifact, remaining)
                except ValueError as exc:
                    raise ExecutionError("artifact_limit", str(exc)) from exc
                remaining -= len(data)
                target = saved.joinpath(*portable_parts(path))
                if target == out / trace:
                    raise ExecutionError("unsafe_artifact", "Artifact overlaps the trace file")
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as handle:
                    handle.write(data)
                artifacts.append({"path": f"{relative}/{path}", "sha256": digest(data),
                                  "bytes": len(data)})
            allowed = {item["path"].removeprefix(relative + "/") for item in artifacts}
            checks = grade(saved, task["checks"], allowed)
            budget = execution.get("max_context_bytes")
            if budget is not None:
                size = measured["context_bytes"]
                if size is None:
                    raise Blocked("Context byte budget cannot be verified for this adapter")
                checks.append({"id": "execution.context-budget", "kind": "max", "path": None,
                               "score": float(size <= budget), "passed": size <= budget,
                               "detail": f"{size} of {budget} bytes", "version": VERSION})
            status = "passed" if all(item["passed"] for item in checks) else "failed"
            if status == "failed":
                reason = "verification_failed"
            measured.update(task_success=int(status == "passed"),
                            quality=sum(item["score"] for item in checks) / len(checks))
            sources.update(task_success="deterministic_checks", quality="deterministic_checks")
    except Blocked as exc:
        status, reason, detail = "blocked", "authorization_or_dependency", str(exc)
    except ExecutionError as exc:
        reason, detail = exc.kind, str(exc)
    except KeyboardInterrupt:
        reason, detail = "interrupted", "Operator interrupted the active trial"
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        reason, detail = "infrastructure", type(exc).__name__
    record = {"schema_version": "1.0", "run_id": run_id, "case_id": task["id"],
              "category": task["category"], "condition_id": condition["id"], "trial": trial,
              "status": status, "reason": reason, "detail": detail, "mode": adapter["mode"],
              "metrics": measured, "metric_sources": sources, "artifacts": artifacts,
              "checks": checks, "trace_path": trace, "evaluator_version": VERSION,
              "command": command}
    append_json(out / trace, event(run_id, "trial.finished", {"status": status, "reason": reason}))
    return record


def run(document: dict, out: Path, *, allow_exec=False, allow_live=False,
        router: Path | None = None, contract: Path | None = None) -> Path:
    validate(document)
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "experiment.json", document)
    environment = {"python": sys.version.split()[0], "platform": platform.platform(),
                   "agentcaliber": __version__, "jsonschema": importlib.metadata.version("jsonschema"),
                   "skillcontract_yaml": None}
    if contract is not None:
        try:
            environment["skillcontract_yaml"] = importlib.metadata.version("PyYAML")
        except importlib.metadata.PackageNotFoundError:
            pass
    components = {name: git_revision(path.resolve()) if path else None
                  for name, path in (("skillrouter", router), ("skillcontract", contract))}
    plans = list(schedule(document))
    protocol = [{"case_id": task["id"], "condition_id": condition["id"], "trial": trial}
                for task, trial, condition in plans]
    manifest = {
        "schema_version": "1.0", "experiment_id": document["id"], "version": document["version"],
        "configuration_sha256": digest(canonical(document)),
        "task_hashes": {task["id"]: digest(canonical(task)) for task in document["tasks"]},
        "created_at": utc(), "environment": environment, "components": components,
        "project_git": git_revision(Path(__file__).resolve().parents[2]),
        "seed": document["execution"]["seed"], "evaluator_version": VERSION,
        "modes": sorted({c["adapter"]["mode"] for c in document["conditions"]}),
        "expected_trials": len(plans), "schedule": protocol, "raw_records": "runs.jsonl",
        "deviations": ["Temporary directories isolate trial files. They do not sandbox processes."],
    }
    write_json(out / "manifest.json", manifest)
    interrupted = False
    statuses = {}
    for task, trial, condition in plans:
        if interrupted:
            record = {"schema_version": "1.0", "run_id": str(uuid4()), "case_id": task["id"],
                      "category": task["category"], "condition_id": condition["id"],
                      "trial": trial, "status": "skipped", "reason": "after_interruption",
                      "mode": condition["adapter"]["mode"], "metrics": dict.fromkeys(METRICS),
                      "metric_sources": dict.fromkeys(METRICS, "unavailable"),
                      "artifacts": [], "checks": [], "trace_path": None, "command": None}
        else:
            record = one_trial(document, task, trial, condition, out, allow_exec=allow_exec,
                               allow_live=allow_live, router=router, contract=contract)
        validate_schema(record, schema("run"))
        append_json(out / "runs.jsonl", record)
        status = record["status"]
        statuses[status] = statuses.get(status, 0) + 1
        interrupted = interrupted or record["reason"] == "interrupted"
    write_json(out / "completion.json", {"finished_at": utc(), "statuses": statuses,
                                          "interrupted": interrupted})
    return out


def dataset(root: Path) -> tuple[dict, dict, list[dict]]:
    document = validate(read_json(checked_path(root, "experiment.json")))
    manifest = read_json(checked_path(root, "manifest.json"))
    if manifest["configuration_sha256"] != digest(canonical(document)):
        raise ValueError("Saved experiment configuration hash mismatch")
    planned = {(task["id"], trial, condition["id"])
               for task, trial, condition in schedule(document)}
    seen, identifiers = set(), set()
    records = read_lines(checked_path(root, "runs.jsonl"), limit=128 * 1024 * 1024)
    definition = schema("run")
    categories = {task["id"]: task["category"] for task in document["tasks"]}
    modes = {condition["id"]: condition["adapter"]["mode"] for condition in document["conditions"]}
    for record in records:
        validate_schema(record, definition)
        key = record["case_id"], record["trial"], record["condition_id"]
        if (key not in planned or key in seen or record["run_id"] in identifiers
                or record["category"] != categories[record["case_id"]]
                or record["mode"] != modes[record["condition_id"]]):
            raise ValueError("Unplanned, inconsistent or duplicate saved record")
        safe_metrics(record)
        seen.add(key)
        identifiers.add(record["run_id"])
    return document, manifest, records


def safe_metrics(record: dict) -> None:
    metrics = record["metrics"]
    expected = {"passed": 1, "failed": 0}.get(record["status"])
    quality = metrics.get("quality")
    if metrics.get("task_success") != expected or (
            expected is not None and (quality is None or not 0 <= quality <= 1)):
        raise ValueError("Status and outcome metrics disagree")
    if expected is None and quality is not None:
        raise ValueError("Non-evaluated run contains an outcome quality")
    if any(value is not None and value < 0 for value in metrics.values()):
        raise ValueError("Negative measurement")


def inspect_evidence(root: Path, record: dict) -> dict:
    artifacts = []
    for item in record["artifacts"]:
        path = checked_path(root, item["path"])
        data = bounded_read(path)
        artifacts.append({**item, "integrity": digest(data) == item["sha256"]
                          and ("bytes" not in item or item["bytes"] == len(data))})
    return {"run_id": record["run_id"], "artifacts": artifacts}


def regrade(root: Path, new_spec: dict, output: Path) -> int:
    original, manifest, records = dataset(root)
    by_case = {task["id"]: task for task in new_spec["tasks"]}
    if set(by_case) != {task["id"] for task in original["tasks"]}:
        raise ValueError("Re-evaluation requires the same case identifiers")
    if original["execution"].get("max_context_bytes") is not None:
        raise ValueError("Re-evaluation of runner-enforced budgets is unsupported")
    count = 0
    with output.open("x", encoding="utf-8") as handle:
        for record in records:
            if record["status"] not in {"passed", "failed"}:
                continue
            if not all(item["integrity"] for item in inspect_evidence(root, record)["artifacts"]):
                raise ValueError("Artifact integrity verification failed")
            folder = f"evidence/{record['run_id']}"
            paths = {item["path"].removeprefix(folder + "/") for item in record["artifacts"]
                     if item["path"].startswith(folder + "/")}
            checks = grade(root / folder, by_case[record["case_id"]]["checks"], paths)
            result = {"run_id": record["run_id"], "original_status": record["status"],
                      "original_config": manifest["configuration_sha256"],
                      "revised_config": digest(canonical(new_spec)),
                      "evaluator_version": VERSION, "checks": checks,
                      "status": "passed" if all(item["passed"] for item in checks) else "failed"}
            handle.write(canonical(result).decode("ascii") + "\n")
            count += 1
    return count
