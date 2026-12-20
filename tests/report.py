#!/usr/bin/env python3
"""Test WFDB implementations against the test records, and report the results.

Usage:

    python3 tests/report.py run --name NAME --version VERSION \\
        --output tests/results/NAME.json -- ADAPTER [ARGUMENTS...]
    python3 tests/report.py render

`run` runs an adapter (see `tests/adapters/README.md`) on every test
case, compares what it returns with the expected values, and writes the
results to a JSON file. `render` writes `IMPLEMENTATIONS.md` from all
the result files in `tests/results`.

The results report what each implementation supports. They are not a
pass or fail check: `run` exits with status 0 whatever the results.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RECORDS = HERE / "records"
RESULTS = HERE / "results"
PAGE = ROOT / "IMPLEMENTATIONS.md"

sys.path.insert(0, str(HERE))
from generate import FEATURES  # noqa: E402

# The exit status with which an adapter reports that the implementation
# does not support what a test case needs.
UNSUPPORTED = 3

# The keys of expected.json that hold values to compare.
COMPARED = [
    "header",
    "signals",
    "segments",
    "comments",
    "samples",
    "time_resolution",
    "custom_types",
    "annotations",
]

TIMEOUT = 60


# --- Comparison ---------------------------------------------------------


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    return a == b


def differences(want, got, where):
    """List how `got` differs from `want`.

    Keys that an adapter leaves out of an object are not compared, since
    not every implementation reports every field.
    """
    if isinstance(want, dict) and isinstance(got, dict):
        out = []
        for key in want:
            if key in got:
                out += differences(want[key], got[key], f"{where}.{key}")
        return out
    if isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got):
            return [f"{where}: expected {len(want)} items, got {len(got)}"]
        if want and not isinstance(want[0], (dict, list)):
            if all(same(w, g) for w, g in zip(want, got, strict=True)):
                return []
            return [f"{where}: expected {short(want)}, got {short(got)}"]
        out = []
        for i, (w, g) in enumerate(zip(want, got, strict=True)):
            out += differences(w, g, f"{where}[{i}]")
        return out
    if same(want, got):
        return []
    return [f"{where}: expected {short(want)}, got {short(got)}"]


def short(value, limit=80):
    text = json.dumps(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


# --- Running an adapter -------------------------------------------------


def prepare(case, tmp):
    """Copy a test case, and create any signal files it leaves out.

    Cases that test only the header have no signal files, but some
    implementations cannot open a record without them, so empty files
    are created.
    """
    shutil.copytree(case, tmp, dirs_exist_ok=True)
    expected = json.loads((case / "expected.json").read_text())
    (tmp / "expected.json").unlink()
    if "samples" not in expected and "annotations" not in expected:
        for signal in expected.get("signals", []):
            path = tmp / signal.get("file_name", "~")
            if signal.get("format") and not path.exists():
                path.write_bytes(b"")
    return expected


def run_case(adapter, case):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        expected = prepare(case, tmp)
        if "annotations" in expected:
            args = ["annotations", str(tmp), expected["record"], expected["annotator"]]
        else:
            args = ["record", str(tmp), expected["record"]]
        result = {"case": case.name, "features": expected["features"]}
        try:
            proc = subprocess.run(
                adapter + args, capture_output=True, text=True, timeout=TIMEOUT
            )
        except subprocess.TimeoutExpired:
            return {**result, "status": "error", "messages": ["timed out"]}
        message = proc.stderr.strip().replace(str(tmp) + "/", "")
        if proc.returncode == UNSUPPORTED:
            return {**result, "status": "unsupported", "messages": [message]}
        if "error" in expected:
            # The case is damaged, and a reader should report it
            if proc.returncode != 0:
                return {**result, "status": "pass", "messages": []}
            return {
                **result,
                "status": "differs",
                "messages": [f"expected an error ({expected['error']}), got values"],
            }
        if proc.returncode != 0:
            return {**result, "status": "error", "messages": [message or "failed"]}
        try:
            got = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            return {**result, "status": "error", "messages": [f"invalid output: {e}"]}
    diffs = []
    for key in COMPARED:
        if key in expected and key in got:
            diffs += differences(expected[key], got[key], key)
    if diffs:
        return {**result, "status": "differs", "messages": diffs}
    return {**result, "status": "pass", "messages": []}


def run(args):
    adapter = args.adapter
    if adapter and adapter[0] == "--":
        adapter = adapter[1:]
    cases = sorted(p for p in RECORDS.iterdir() if p.is_dir())
    results = [run_case(adapter, case) for case in cases]
    report = {
        "name": args.name,
        "version": args.version,
        "url": args.url,
        "date": date.today().isoformat(),
        "results": results,
    }
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    summary = ", ".join(f"{n} {status}" for status, n in sorted(counts.items()))
    print(f"{args.name} {args.version}: {summary}")


# --- Rendering ----------------------------------------------------------

SYMBOLS = {
    "pass": "✅ Yes",
    "partly": "⚠️ Partly",
    "differs": "❌ Differs",
    "unsupported": "➖ No",
}


def feature_status(results, feature):
    statuses = {r["status"] for r in results if feature in r["features"]}
    if not statuses:
        return None
    if statuses == {"pass"}:
        return "pass"
    if "pass" in statuses:
        return "partly"
    if statuses == {"unsupported"}:
        return "unsupported"
    return "differs"


def render(args):
    reports = [json.loads(p.read_text()) for p in sorted(RESULTS.glob("*.json"))]
    lines = [
        "# Implementations",
        "",
        "> This page is generated by `tests/report.py` from the results in",
        "> [`tests/results`](./tests/results). Do not edit it by hand.",
        "",
        "This page shows which features of the WFDB specification each",
        "implementation reads as the specification describes. It is based on",
        "the [test records](./tests/README.md), and is updated by a scheduled",
        "workflow. It is informative: implementations are not required to",
        "support every feature.",
        "",
        "- ✅ Yes: every test of the feature gives the expected values.",
        "- ⚠️ Partly: some tests of the feature give the expected values.",
        "- ❌ Differs: the implementation reads the feature, but gives values",
        "  that differ from the specification.",
        "- ➖ No: the implementation does not support the feature.",
        "",
        "Some differences are deliberate choices of the specification, listed",
        "in [Differences from the WFDB Application Guide]"
        "(./spec/appendices/differences.md).",
        "",
    ]
    header = ["Feature"] + [
        f"[{r['name']}]({r['url']}) {r['version']}"
        if r.get("url")
        else f"{r['name']} {r['version']}"
        for r in reports
    ]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for key, (title, link) in FEATURES.items():
        cells = [f"[{title}](./{link})"]
        for r in reports:
            status = feature_status(r["results"], key)
            cells.append(SYMBOLS.get(status, "—"))
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    for r in reports:
        lines += [f"## {r['name']} {r['version']}", ""]
        lines.append(f"Tested on {r['date']}.")
        lines.append("")
        problems = [x for x in r["results"] if x["status"] != "pass"]
        if not problems:
            lines += ["Every test case gives the expected values.", ""]
            continue
        lines += ["Test cases that did not give the expected values:", ""]
        for x in problems:
            status = {"error": "failed"}.get(x["status"], x["status"])
            lines.append(f"- [`{x['case']}`](./tests/records/{x['case']}) ({status})")
            for message in x["messages"][:5]:
                message = message.replace("\n", " ").replace("`", "'")
                lines.append(f"  - `{message}`" if message else "  - (no message)")
            if len(x["messages"]) > 5:
                lines.append(f"  - and {len(x['messages']) - 5} more")
        lines.append("")
    PAGE.write_text("\n".join(lines))
    print(f"Wrote {PAGE.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="run an adapter on the test records")
    p.add_argument("--name", required=True, help="name of the implementation")
    p.add_argument("--version", required=True, help="version tested")
    p.add_argument("--url", help="home page of the implementation")
    p.add_argument("--output", required=True, help="file to write the results to")
    p.add_argument("adapter", nargs=argparse.REMAINDER, help="adapter command")
    p.set_defaults(func=run)
    p = sub.add_parser("render", help="write IMPLEMENTATIONS.md")
    p.set_defaults(func=render)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
