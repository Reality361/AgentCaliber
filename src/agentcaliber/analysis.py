"""Descriptive summaries and paired task-level inference."""
from collections import Counter, defaultdict
from math import sqrt
from random import Random
from statistics import mean, median, stdev, quantiles


def describe(values):
    if not values:
        return {"n": 0, "mean": None, "median": None, "stdev": None, "p95": None}
    return {"n": len(values), "mean": mean(values), "median": median(values),
            "stdev": stdev(values) if len(values) > 1 else None,
            "p95": quantiles(values, n=20, method="inclusive")[18] if len(values) > 1 else values[0]}


def wilson(successes, n):
    if not n:
        return None
    p, z = successes / n, 1.959963984540054
    center = p + z*z/(2*n)
    radius = z*sqrt(p*(1-p)/n + z*z/(4*n*n))
    denominator = 1 + z*z/n
    return [max(0, (center-radius)/denominator), min(1, (center+radius)/denominator)]


def paired(left, right, metric, seed):
    clusters = defaultdict(list)
    for key in sorted(left.keys() & right.keys()):
        a, b = left[key]["metrics"].get(metric), right[key]["metrics"].get(metric)
        if a is not None and b is not None:
            clusters[key[0]].append(b-a)
    effects = {case: mean(values) for case, values in clusters.items()}
    values = list(effects.values())
    interval = None
    if len(values) >= 5:
        rng = Random(seed)
        samples = [mean(rng.choices(values, k=len(values))) for _ in range(2000)]
        cuts = quantiles(samples, n=40, method="inclusive")
        interval = [cuts[0], cuts[-1]]
    interpretation = "insufficient evidence"
    if interval is not None:
        interpretation = ("observed increase" if interval[0] > 0 else
                          "observed decrease" if interval[1] < 0 else "no clear difference")
    return {"effect": mean(values) if values else None, "per_task": effects,
            "pairs": sum(map(len, clusters.values())), "task_clusters": len(values),
            "bootstrap_95": interval, "interpretation": interpretation}


def pareto(points, directions):
    if not directions or set(directions.values()) - {"min", "max"}:
        raise ValueError("Pareto directions must be min or max")
    complete = {name: [row[key]*(1 if d == "max" else -1) for key, d in directions.items()]
                for name, row in points.items()
                if all(row.get(key) is not None for key in directions)}
    dominated = {}
    for name, values in complete.items():
        rivals = [other for other, candidate in complete.items()
                  if all(a <= b for a, b in zip(values, candidate))
                  and any(a < b for a, b in zip(values, candidate))]
        if rivals:
            dominated[name] = rivals
    return {"frontier": sorted(complete.keys()-dominated.keys()), "dominated_by": dominated,
            "missing": sorted(points.keys()-complete.keys()), "directions": directions}


def summarize(rows, planned, trials):
    counts = Counter(row["status"] for row in rows)
    n = counts["passed"] + counts["failed"]
    metrics = defaultdict(list)
    by_case = defaultdict(set)
    for row in rows:
        by_case[row["case_id"]].add(row["status"])
        for name, value in row["metrics"].items():
            if value is not None:
                metrics[name].append(value)
    costs = metrics["cost_usd"]
    return {"statuses": dict(counts), "planned": planned, "evaluated": n,
            "missing": planned-len(rows), "verified_yield": counts["passed"]/planned,
            "success_rate": counts["passed"]/n if n else None,
            "wilson_95": wilson(counts["passed"], n) if trials == 1 else None,
            "metrics": {name: describe(values) for name, values in metrics.items()},
            "cost_per_verified_success": sum(costs)/counts["passed"]
            if len(costs) == planned and counts["passed"] else None,
            "discordant_cases": sum(len(states) > 1 for states in by_case.values()),
            "failure_reasons": dict(Counter(row.get("reason") or row["status"]
                                            for row in rows if row["status"] != "passed"))}


def index(rows, condition):
    return {(r["case_id"], r["trial"]): r for r in rows if r["condition_id"] == condition}


def analyze(doc, rows, directions=None):
    n = doc["execution"]["trials"]
    categories = Counter(t["category"] for t in doc["tasks"])
    total = len(doc["tasks"])*n
    baseline = next(c["id"] for c in doc["conditions"] if c["role"] == "baseline")
    summaries, comparisons, points = {}, {}, {}
    for condition in doc["conditions"]:
        name = condition["id"]
        selected = list(index(rows, name).values())
        data = summarize(selected, total, n)
        data["categories"] = {
            category: summarize([r for r in selected if r["category"] == category], count*n, n)
            for category, count in categories.items()
        }
        summaries[name] = data
        points[name] = {"verified_yield": data["verified_yield"],
                        **{key: metric["mean"] if metric["n"] == total else None
                           for key, metric in data["metrics"].items()}}
    before = summaries[baseline]["success_rate"]
    for name, data in summaries.items():
        if name == baseline:
            continue
        after = data["success_rate"]
        diff = after-before if before is not None and after is not None else None
        left, right = index(rows, baseline), index(rows, name)
        comparisons[name] = {"percentage_points": diff*100 if diff is not None else None,
                             "absolute": diff, "relative": diff/before if diff is not None and before else None,
                             "paired": paired(left, right, doc["hypothesis"]["primary_metric"],
                                              doc["execution"]["seed"])}
    return {"baseline": baseline, "conditions": summaries, "comparisons": comparisons,
            "points": points, "pareto": pareto(points, directions or
                                              {"verified_yield": "max", "latency_ms": "min"})}


def regression(current, previous, condition=None):
    doc, _, new_rows = current
    old, _, old_rows = previous
    tasks = {t["id"]: t for t in doc["tasks"]}
    if (doc["id"] != old["id"] or tasks != {t["id"]: t for t in old["tasks"]}
            or doc["execution"] != old["execution"]):
        return {"verdict": "INCONCLUSIVE", "reasons": ["Task or execution protocol differs"]}
    condition = condition or next(c["id"] for c in doc["conditions"] if c["role"] == "baseline")
    adapters = [{c["id"]: c["adapter"] for c in spec["conditions"]}.get(condition)
                for spec in (old, doc)]
    if not all(adapters) or any(adapters[0].get(key) != adapters[1].get(key)
                                for key in ("mode", "model")):
        return {"verdict": "INCONCLUSIVE", "reasons": ["Condition, execution mode or model differs"]}
    left, right = index(old_rows, condition), index(new_rows, condition)
    paired_result = paired(left, right, "task_success", doc["execution"]["seed"])
    thresholds = doc.get("regression", {})
    reasons, unavailable = [], []
    result = {"condition": condition, "paired": paired_result,
              "new_failure_reasons": sorted({r.get("reason") for r in right.values() if r.get("reason")}
                                            - {r.get("reason") for r in left.values() if r.get("reason")})}
    if (paired_result["pairs"] != len(tasks)*doc["execution"]["trials"]
            or paired_result["pairs"] < thresholds.get("min_complete_pairs", 2)):
        return {**result, "verdict": "INCONCLUSIVE", "reasons": ["Incomplete evaluated pairs"]}
    groups = defaultdict(list)
    for case, value in paired_result["per_task"].items():
        groups[tasks[case]["category"]].append(value)
        if -value > thresholds.get("max_task_drop", 1):
            reasons.append(f"{case}: task success drop")
    for category, values in groups.items():
        if -mean(values) > thresholds.get("max_category_drop", 1):
            reasons.append(f"{category}: category success drop")
    if -paired_result["effect"] > thresholds.get("max_success_drop", 0):
        reasons.append("Aggregate success drop")
    if "max_latency_increase_fraction" in thresholds:
        samples = [[r["metrics"].get("latency_ms") for r in group.values()]
                   for group in (left, right)]
        if any(None in s for s in samples) or not sum(samples[0]):
            unavailable.append("Latency comparison unavailable")
        elif mean(samples[1])/mean(samples[0])-1 > thresholds["max_latency_increase_fraction"]:
            reasons.append("Mean latency increased beyond threshold")
    return {**result, "verdict": "FAIL" if reasons else "INCONCLUSIVE" if unavailable else "PASS",
            "reasons": reasons + unavailable}
