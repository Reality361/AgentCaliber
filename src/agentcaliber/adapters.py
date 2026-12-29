from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .io import canonical, read_json, write_json


class Blocked(RuntimeError):
    pass


class ExecutionError(RuntimeError):
    def __init__(self, kind: str, detail: str):
        self.kind = kind
        super().__init__(detail)


@dataclass
class Observation:
    artifacts: list[str]
    metrics: dict[str, float] = field(default_factory=dict)
    command: list[str] | None = None


def reference(strategy: str, task: dict, root: Path) -> Observation:
    metrics = {}
    if strategy in {"copy", "faulty"}:
        output = {"name": task["name"], "quantity": task["quantity"]}
        if strategy == "faulty" and task["inject_fault"]:
            output["quantity"] += 1
    elif strategy in {"prefix", "ranked"}:
        ranking = task["records"]
        if strategy == "ranked":
            ranking = sorted(ranking, key=lambda record: -record["relevance"])
        chosen = []
        for record in ranking:
            candidate = chosen + [{"id": record["id"], "text": record["text"]}]
            if len(canonical(candidate)) <= task["budget"]:
                chosen = candidate
            elif strategy == "prefix":
                break
        size = len(canonical(chosen))
        output = {"ids": [record["id"] for record in chosen], "records": chosen,
                  "context_bytes": size}
        metrics["context_bytes"] = size
    elif strategy == "first-match":
        names = [item["id"] for item in task["catalog"][:1]]
        output = {"selected": names, "context_tokens": task["catalog"][0]["tokens"]}
        metrics["context_tokens"] = output["context_tokens"]
    else:
        output = {"quantity": task["quantity"] + int(task["inject_fault"]),
                  "verification": "unverified"}
    write_json(root / "answer.json", output)
    return Observation(["answer.json"], metrics)


def environment(allow: list[str]) -> dict[str, str]:
    ordinary = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "LANG", "LC_ALL"}
    forbidden = ("TOKEN", "SECRET", "PASSWORD", "KEY", "CREDENTIAL", "AUTH",
                 "PYTHON", "PROXY", "HOME", "PROFILE")
    explicitly = {key.upper() for key in allow}
    if any(fragment in key for key in explicitly for fragment in forbidden):
        raise Blocked("Sensitive and interpreter environment overrides are disallowed")
    env = {key: value for key, value in os.environ.items()
           if key.upper() in ordinary | explicitly}
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def process(argv: list[str], root: Path, timeout: float, limit: int,
            env: dict[str, str]) -> bytes:
    output = [bytearray(), bytearray()]
    overflow = threading.Event()
    guard = threading.Lock()
    if not Path(argv[0]).is_absolute() or Path(argv[0]).suffix.lower() in {".bat", ".cmd"}:
        raise Blocked("Use an absolute native executable path, with a separate argument array")
    if any("\x00" in arg for arg in argv):
        raise Blocked("Command contains a null byte")
    try:
        child = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:
        raise ExecutionError("dependency", f"Could not start executable ({type(exc).__name__})") from exc

    def drain(stream, destination):
        with stream:
            while data := stream.read1(8192):
                with guard:
                    capacity = limit - sum(map(len, output))
                    if len(data) > capacity:
                        overflow.set()
                        return
                    destination.extend(data)

    threads = [threading.Thread(target=drain, args=(stream, destination), daemon=True)
               for stream, destination in zip((child.stdout, child.stderr), output)]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + timeout
    try:
        while child.poll() is None or any(thread.is_alive() for thread in threads):
            if overflow.is_set():
                raise ExecutionError("output_limit", "Combined subprocess output exceeded the limit")
            if time.monotonic() >= deadline:
                raise ExecutionError("timeout", "Subprocess exceeded its time budget")
            time.sleep(0.01)
        if overflow.is_set():
            raise ExecutionError("output_limit", "Combined subprocess output exceeded the limit")
        if child.returncode:
            raise ExecutionError("exit", f"Subprocess exited with code {child.returncode}")
        return bytes(output[0])
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()


def execute(adapter: dict, root: Path, execution: dict, *, allow_exec: bool,
            allow_live: bool, router: Path | None, contract: Path | None) -> Observation:
    kind, mode = adapter["kind"], adapter["mode"]
    task = read_json(root / "input.json")["task"]
    if kind == "reference":
        return reference(adapter["strategy"], task, root)
    timeout, limit = execution["timeout_seconds"], execution["max_output_bytes"]
    if kind == "subprocess":
        if not allow_exec or (mode == "live" and not allow_live):
            raise Blocked("Enable trusted subprocess execution and explicitly authorize live runs")
        argv = [sys.executable if index == 0 and value == "{python}"
                else {"{input}": str(root / "input.json"), "{workspace}": str(root)}.get(value, value)
                for index, value in enumerate(adapter["argv"])]
        process(argv, root, timeout, limit, environment(adapter.get("env", [])))
        return Observation(adapter["artifacts"], command=argv)
    component = router if kind == "skillrouter" else contract
    if not allow_exec or component is None:
        raise Blocked(f"Provide a trusted {kind} checkout and enable subprocess execution")
    source = component.resolve() / ("src" if kind == "skillcontract" else "")
    if not (source / kind / "__init__.py").is_file():
        raise Blocked(f"Could not find the {kind} package in the supplied checkout")
    script = Path(__file__).with_name("component_worker.py")
    argv = [sys.executable, "-I", "-B", str(script), kind, str(source)]
    process(argv, root, timeout, limit, environment([]))
    output = read_json(root / "answer.json")
    metrics = {"context_tokens": output["context_tokens"]} if kind == "skillrouter" else {}
    return Observation(["answer.json"], metrics, argv)
