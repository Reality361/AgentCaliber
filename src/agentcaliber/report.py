"""Offline reports derived from stored evaluation records."""
from csv import DictWriter
from html import escape
from io import StringIO
from json import dumps
from urllib.parse import quote

from .analysis import analyze, regression
from .io import portable_parts


def shown(value, percent=False):
    if value is None:
        return "Unavailable"
    if percent:
        return f"{100*value:.1f}%"
    return f"{value:.4g}" if isinstance(value, float) else str(value)


def table(headers, rows):
    head = "".join(f"<th scope='col'>{escape(str(item))}</th>" for item in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(item))}</td>" for item in row) + "</tr>"
                   for row in rows)
    return f"<div class='scroll'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def evidence(rows, evidence_prefix):
    items = []
    for row in rows:
        checks = table(("Check", "Score", "Detail"),
                       [(c["id"], c["score"], c["detail"]) for c in row.get("checks", [])])
        links = []
        for path in [*(item["path"] for item in row["artifacts"]), row["trace_path"]]:
            if path is not None:
                portable_parts(path)
                links.append(f'<li><a href="{escape(evidence_prefix + quote(path))}">{escape(path)}</a></li>')
        label = " / ".join(str(row[key]) for key in ("case_id", "condition_id", "trial", "status"))
        detail = escape(str(row.get("detail") or row.get("reason") or ""))
        items.append(f"<details><summary>{escape(label)}</summary><p>{detail}</p>{checks}"
                     f"<ul>{''.join(links)}</ul></details>")
    return "".join(items)


def plot(points, resource, directions):
    available = {key: (value.get(resource), value.get("verified_yield"))
                 for key, value in points.items() if value.get(resource) is not None}
    if not available:
        return f"<p>{escape(resource)} measurements are unavailable.</p>"
    xmax = max(v[0] for v in available.values()) or 1
    colors = ("#237A6B", "#365B78", "#8B573E", "#644E88")
    markers = []
    for i, (key, (resource_value, quality)) in enumerate(available.items()):
        x, y = 80 + resource_value / xmax * 420, 235 - quality * 190
        markers.append(f"<circle cx='{x:.2f}' cy='{y:.2f}' r='6' fill='{colors[i%4]}'>"
                       f"<title>{escape(key)}: {resource_value:.4g}, {quality:.1%}</title></circle>")
    return ("<svg viewBox='0 0 560 292' role='img' aria-label='Verified yield versus "
            f"{escape(resource)}'><path d='M80 45V235H520' fill='none' stroke='#536475'/>"
            "<text x='16' y='50'>100%</text><text x='31' y='239'>0%</text>"
            f"<text x='78' y='258'>0</text><text x='465' y='258'>{xmax:.4g}</text>"
            f"<text x='210' y='285'>{escape(resource)}</text>{''.join(markers)}</svg>"
            + table(("Condition", resource, "Verified yield"),
                    [(key, shown(x), shown(y, True)) for key, (x, y) in available.items()]))


STYLE = """*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:#213343;
font:16px/1.55 system-ui,sans-serif}header{background:#143d3b;color:white;padding:3rem max(5vw,1rem)}
main{max-width:1120px;margin:auto;padding:1rem}section{background:white;border:1px solid #dbe4e8;
border-radius:.55rem;margin:1rem 0;padding:clamp(1rem,3vw,2rem)}h1{font-size:clamp(2rem,5vw,3.6rem);
margin:0;line-height:1.1}h2{color:#194f48;margin-top:0}h3{color:#365b78}p{max-width:78ch}
table{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid #dde6eb;padding:.55rem .75rem}th{background:#edf4f3}
.scroll{overflow-x:auto}details{border-bottom:1px solid #dbe4e8;padding:.4rem 0}
summary{cursor:pointer;font-weight:600}a{color:#245d79}svg{width:min(100%,650px)}
pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#365b78}"""


def render(data, format, *, evidence_prefix="", directions=None, baseline=None):
    doc, manifest, rows = data
    result = analyze(doc, rows, directions)
    comparison = regression(data, baseline) if baseline is not None else None
    if format == "json":
        return dumps({"manifest": manifest, "analysis": result, "regression": comparison},
                     indent=2, allow_nan=False) + "\n"
    if format == "csv":
        out = StringIO()
        metrics = sorted({name for row in rows for name in row["metrics"]})
        fields = ["run_id", "case_id", "condition_id", "category", "trial", "mode",
                  "status", "reason", *metrics]
        writer = DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row["metrics"].get(key, row.get(key)) for key in fields})
        return out.getvalue()
    conditions = result["conditions"]
    overview = [(key, value["planned"], value["evaluated"], value["missing"],
                 shown(value["success_rate"], True), shown(value["verified_yield"], True),
                 shown(value["metrics"].get("latency_ms", {}).get("median")),
                 str(value["statuses"]), str(value["failure_reasons"]))
                for key, value in conditions.items()]
    if format == "markdown":
        lines = [f"# {doc['id']}", "", doc["question"], "",
                 f"Configuration SHA-256: {manifest['configuration_sha256']}", "",
                 "| Condition | Planned | Evaluated | Missing | Success | Verified yield | Median ms | Statuses | Reasons |",
                 "|---|---:|---:|---:|---:|---:|---:|---|---|",
                 *("| " + " | ".join(map(str, row)) + " |" for row in overview),
                 "", "## Comparisons", "", "    " + repr(result["comparisons"]),
                 "", "## Pareto frontier", "", "    " + repr(result["pareto"])]
        if comparison:
            lines += ["", "## Regression", "", "    " + repr(comparison)]
        return "\n".join(lines) + "\n"
    esc = lambda value: escape(str(value))
    condition_info = [(c["id"], c["role"], c["adapter"]["mode"], c["adapter"].get("version", ""))
                      for c in doc["conditions"]]
    categories = [(name, group, result_["evaluated"], shown(result_["success_rate"], True))
                  for name, condition in conditions.items()
                  for group, result_ in condition["categories"].items()]
    comparisons = [(name, shown(c["percentage_points"]), shown(c["relative"], True),
                    shown(c["paired"]["effect"]), c["paired"]["task_clusters"],
                    c["paired"]["bootstrap_95"], c["paired"]["interpretation"])
                   for name, c in result["comparisons"].items()]
    resources = [(condition, key, stat["n"], shown(stat["median"]), shown(stat["p95"]),
                  shown(stat["stdev"]))
                 for condition, value in conditions.items() for key, stat in value["metrics"].items()
                 if key not in {"quality", "task_success"} and stat["n"]]
    frontier = result["pareto"]
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(doc['id'])} | AgentCaliber</title><style>{STYLE}</style>
<header><p>AgentCaliber experiment report</p><h1>{esc(doc['id'])}</h1>
<p>{esc(doc['question'])}</p></header><main>
<section><h2>Experiment overview</h2><p>Version {esc(doc['version'])} · {len(doc['tasks'])} cases ·
{doc['execution']['trials']} repetitions · {len(rows)} of {manifest['expected_trials']} planned trials recorded</p>
{table(("Condition","Role","Execution mode","Declared version"), condition_info)}
<p>Component provenance</p><pre>{esc(dumps(manifest['components'], indent=2))}</pre></section>
<section><h2>Performance and reliability</h2>
{table(("Condition","Planned","Evaluated","Missing","Success","Verified yield","Median ms","Statuses","Failure reasons"),overview)}
<h3>Category outcomes</h3>{table(("Condition","Category","Evaluated","Success"), categories)}
<h3>Comparison against {esc(result['baseline'])}</h3>
{table(("Condition","Success change (pp)","Relative change","Primary paired effect","Case clusters","Exploratory 95% interval","Interpretation"),comparisons)}
<p>Cases with mixed run statuses: {esc({k:v['discordant_cases'] for k,v in conditions.items()})}</p>
<p>Regression: {esc(comparison if comparison else "No reference dataset supplied")}</p></section>
<section><h2>Resource and quality trade-offs</h2>
{plot(result['points'], 'latency_ms', frontier['directions'])}
{table(("Condition","Measured metric","Observations","Median","P95","Sample SD"), resources)}
<p>Observed Pareto frontier: {esc(frontier['frontier'])}</p>
<p>Directions: {esc(frontier['directions'])}. Dominated: {esc(frontier['dominated_by'])}.
Missing eligible measurements: {esc(frontier['missing'])}.</p></section>
<section><h2>Run evidence</h2>{evidence(rows, evidence_prefix)}</section>
<section><h2>Reproduction and interpretation</h2>
<p>Configuration SHA-256 <code>{esc(manifest['configuration_sha256'])}</code></p>
<pre>agentcaliber run PATH/experiment.json --out results/reproduction
agentcaliber report PATH --format html --out report.html</pre>
<p>Success divides passes by evaluated trials. Verified yield divides passes by all planned trials.
Intervals resample task clusters and describe the selected fixture variation. Reference and component
results characterize the stated protocol and fixture set. Blank resource measurements are unavailable.
Wall-clock comparisons include adapter startup and can vary with host load.</p>
<p>{esc(' '.join(manifest['deviations']))}</p></section></main></html>"""
