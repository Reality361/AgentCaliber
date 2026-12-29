"""Isolated invocation of optional, trusted local components."""

import json
import sys
from pathlib import Path


def route(task):
    from skillrouter.catalog import Catalog, Skill
    from skillrouter.router import Router

    catalog = Catalog(Skill.from_dict(row) for row in task["catalog"])
    report = Router(catalog).route(task["query"], task["budget"],
                                   capabilities=task["capabilities"])
    return {"selected": report["selected"], "context_tokens": report["used_tokens"],
            "router_report": report}


def verify(task):
    from skillcontract import CheckResult, Contract, run

    state = {"quantity": None}

    def execute(context):
        context["quantity"] = task["quantity"] + int(task["inject_fault"])

    def accurate(context):
        return CheckResult(context["quantity"] == task["quantity"], "Quantity matches input")

    report = run(Contract(skill="record-transfer", postconditions=("accurate",)),
                 state, checks={"accurate": accurate}, execute=execute).to_dict()
    return {"quantity": state["quantity"], "verification": report["status"],
            "contract_report": report}


if __name__ == "__main__":
    kind, source = sys.argv[1:]
    sys.path.insert(0, source)
    task = json.loads(Path("input.json").read_text(encoding="utf-8"))["task"]
    result = {"skillrouter": route, "skillcontract": verify}[kind](task)
    Path("answer.json").write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
