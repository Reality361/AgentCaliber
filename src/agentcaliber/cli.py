"""AgentCaliber terminal interface."""
from argparse import ArgumentParser
from importlib.resources import files
import json
import os
from pathlib import Path
import sys

from . import __version__
from .analysis import regression
from .io import parse_json, write_json
from .report import render
from .runner import dataset, inspect_evidence, regrade, run
from .spec import load, validate
from .traces import import_trace


def parser():
    app = ArgumentParser(prog="agentcaliber", description="Run and inspect local agent evaluations.")
    app.add_argument("--version", action="version", version=__version__)
    commands = app.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor", help="Show local installation information")
    init = commands.add_parser("init", help="Write a starter experiment")
    init.add_argument("path", type=Path, nargs="?", default=Path("experiment.json"))
    verify = commands.add_parser("validate", help="Validate an experiment specification")
    verify.add_argument("spec", type=Path)
    for name in ("run", "demo"):
        command = commands.add_parser(name, help="Execute an experiment")
        if name == "run":
            command.add_argument("spec", type=Path)
            command.add_argument("--allow-exec", action="store_true")
            command.add_argument("--allow-live", action="store_true")
            command.add_argument("--skillrouter", type=Path)
            command.add_argument("--skillcontract", type=Path)
        command.add_argument("--out", type=Path)
    for name in ("compare", "analyze", "report", "regression", "evidence", "regrade"):
        command = commands.add_parser(name, help=f"{name.capitalize()} saved evaluation records")
        command.add_argument("results", type=Path)
        if name in {"compare", "analyze", "report"}:
            command.add_argument("--metric", action="append", default=[], metavar="NAME=min|max")
        if name == "report":
            command.add_argument("--format", choices=("html", "markdown", "json", "csv"), default="html")
            command.add_argument("--out", type=Path)
            command.add_argument("--baseline", type=Path)
        if name == "regression":
            command.add_argument("--baseline", type=Path, required=True)
            command.add_argument("--condition")
        if name == "evidence":
            command.add_argument("--run-id")
        if name == "regrade":
            command.add_argument("--spec", type=Path, required=True)
            command.add_argument("--out", type=Path, required=True)
    trace = commands.add_parser("trace", help="Validate and read portable JSONL events")
    trace.add_argument("path", type=Path)
    trace.add_argument("--run-id")
    return app


def demo_spec():
    return validate(parse_json(files("agentcaliber").joinpath("data", "demo.json").read_bytes()))


def output(value):
    print(json.dumps(value, indent=2, allow_nan=False))


def dispatch(args):
    action = args.action
    if action == "doctor":
        output({"version": __version__, "python": sys.version.split()[0], "offline_demo": bool(demo_spec())})
        return 0
    if action == "init":
        write_json(args.path, demo_spec())
        return 0
    if action == "validate":
        output({"valid": True, "experiment": load(args.spec)["id"]})
        return 0
    if action in {"demo", "run"}:
        doc = demo_spec() if action == "demo" else load(args.spec)
        out = args.out or Path(doc.get("output", f"results/{doc['id']}"))
        result = run(doc, out, allow_exec=getattr(args, "allow_exec", False),
                     allow_live=getattr(args, "allow_live", False),
                     router=getattr(args, "skillrouter", None),
                     contract=getattr(args, "skillcontract", None))
        from .io import read_json
        completion = read_json(result / "completion.json")
        counts = completion["statuses"]
        output({"results": str(result), "statuses": counts})
        return 130 if completion["interrupted"] else 2 if counts.get("error") or counts.get("blocked") else 0
    if action == "trace":
        output(import_trace(args.path, args.run_id))
        return 0
    data = dataset(args.results)
    if action == "regression":
        result = regression(data, dataset(args.baseline), args.condition)
        output(result)
        return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 3}[result["verdict"]]
    if action == "evidence":
        chosen = [r for r in data[2] if args.run_id is None or args.run_id == r["run_id"]]
        if args.run_id and not chosen:
            raise ValueError("Unknown run ID")
        findings = [inspect_evidence(args.results, row) for row in chosen]
        output(findings)
        return int(any(not item["integrity"] for r in findings for item in r["artifacts"]))
    if action == "regrade":
        output({"runs_regraded": regrade(args.results, load(args.spec), args.out)})
        return 0
    directions = dict(metric.split("=", 1) for metric in args.metric) or None
    format_ = args.format if action == "report" else "json"
    out = getattr(args, "out", None)
    prefix = ""
    if format_ == "html" and out is not None:
        from urllib.parse import quote
        relative = os.path.relpath(args.results.resolve(), out.resolve().parent).replace(os.sep, "/")
        prefix = "" if relative == "." else quote(relative) + "/"
    baseline = getattr(args, "baseline", None)
    result = render(data, format_, evidence_prefix=prefix, directions=directions,
                    baseline=dataset(baseline) if baseline else None)
    if out:
        with out.open("x", encoding="utf-8", newline="") as handle:
            handle.write(result)
    else:
        sys.stdout.write(result)
    return 0


def main(argv=None):
    app = parser()
    try:
        return dispatch(app.parse_args(argv))
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        print(f"agentcaliber: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
