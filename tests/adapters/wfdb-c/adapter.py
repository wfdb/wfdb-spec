#!/usr/bin/env python3
"""Adapter for WFDB C.

Usage:

    adapter.py DUMP record DIRECTORY RECORD
    adapter.py DUMP annotations DIRECTORY RECORD ANNOTATOR
    adapter.py DUMP write DIRECTORY < input.json

DUMP is the program compiled from dump.c. This adapter runs it, and
converts what it prints to the form described in tests/adapters/README.md.
To write, it runs the program compiled from write.c, which must be in the
same directory as DUMP and named `write`, with the values of input.json.

WFDB C represents some values differently from the
specification, and these are converted:

- An uncalibrated signal has an ADC gain of 0, reported as null.
- Units that are not given are a null pointer, which the library
  documents as millivolts.
- A signal with no description is given the description
  "record NAME, signal N", reported as null.

The library does not report the skew, byte offset or checksum of a
signal, or the segments of a multi-segment record, so these are left
out. It checks checksums itself, and reports a mismatch as an error.
"""

import json
import os
import re
import subprocess
import sys


def fail(message, status=1):
    print(message, file=sys.stderr)
    sys.exit(status)


def base_time_and_date(text):
    """Parse the base time and date that mstimstr(0) returns."""
    match = re.fullmatch(
        r"\s*\[(\d+):(\d+):(\d+)\.(\d+)(?: (\d+)/(\d+)/(\d+))?\]\s*", text
    )
    if not match:
        return None, None  # no base time: the library shows elapsed time
    h, m, s, ms, day, month, year = match.groups()
    time = f"{int(h):02d}:{int(m):02d}:{int(s):02d}.{ms}"
    date = f"{int(year):04d}-{int(month):02d}-{int(day):02d}" if day else None
    return time, date


def text(value):
    """Escape a value for write.c."""
    value = "" if value is None else str(value)
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def write_input(given):
    """Convert input.json to the input of write.c."""
    lines = []
    if "annotations" in given:
        lines.append(["A", given["record"], given["annotator"]])
        for a in given["annotations"]:
            lines.append(
                ["N", a["time"], a["type"], a["subtype"], a["channel"], a["number"]]
                + ([a["aux"]] if a["aux"] else [])
            )
    else:
        header = given["header"]
        base = ""
        if header.get("base_time"):
            base = header["base_time"]
            if header.get("base_date"):
                y, m, d = header["base_date"].split("-")
                base += f" {d}/{m}/{y}"
        lines.append(["R", given["record"], repr(header["sampling_frequency"]), base])
        for s in given["signals"]:
            gain = s["adc_gain"] if s["adc_gain"] is not None else 0
            lines.append(
                [
                    "S",
                    s["file_name"],
                    s["format"],
                    repr(gain),
                    s["baseline"],
                    s["units"],
                    s["name"],
                ]
            )
        for c in given["comments"]:
            lines.append(["C", c])
        for frame in zip(*given["samples"], strict=True):
            lines.append(["V"] + ["I" if v is None else v for v in frame])
    return "".join("\t".join(text(x) for x in line) + "\n" for line in lines)


def write(dump, directory):
    given = json.load(sys.stdin)
    if given.get("archive"):
        fail("WFDB C does not write record archives", 3)
    program = os.path.join(os.path.dirname(os.path.abspath(dump)), "write")
    proc = subprocess.run(
        [program],
        input=write_input(given),
        cwd=directory,
        env={**os.environ, "WFDB": "."},
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or proc.stderr.strip():
        fail(proc.stderr.strip() or "WFDB C could not write the record")


def main():
    if sys.argv[2] == "write":
        write(sys.argv[1], sys.argv[3])
        return
    dump, command, directory, record, *rest = sys.argv[1:]
    if record.endswith(".wfdb"):
        fail("WFDB C does not read record archives", 3)
    try:
        with open(os.path.join(directory, record + ".hea"), "rb") as f:
            start = f.read(64)
    except OSError:
        start = b""
    if start.lstrip(b"\xef\xbb\xbf").lstrip(b" \t\r\n").startswith(b"{"):
        fail("WFDB C does not read JSON header files", 3)
    proc = subprocess.run(
        [os.path.abspath(dump), record, *rest],
        cwd=directory,
        env={**os.environ, "WFDB": "."},
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        fail(proc.stderr.strip() or "WFDB C could not read the record")
    if "checksum" in proc.stderr:
        fail(proc.stderr.strip())
    got = json.loads(proc.stdout)
    # WFDB C reports a signal file that ends before the number of frames
    # only on standard error, after returning the frames before it. Cases
    # that test only the header have empty signal files, from which no
    # frames are read, so those are not reported.
    if "unexpected EOF" in proc.stderr and any(got["samples"]):
        fail(proc.stderr.strip())

    if command == "annotations":
        print(
            json.dumps(
                {
                    "time_resolution": got["time_resolution"] or None,
                    "custom_types": [
                        {"type": t, "mnemonic": m, "description": d or None}
                        for t, m, d in got["custom_types"]
                    ],
                    "annotations": [a for a in got["annotations"] if a["type"] != 0],
                }
            )
        )
        return

    time, date = base_time_and_date(got["base"])
    signals = []
    for i, s in enumerate(got["signals"]):
        name = s["description"]
        if name == f"record {record}, signal {i}":
            name = None
        signals.append(
            {
                "file_name": s["file_name"],
                "format": s["format"],
                "samples_per_frame": s["samples_per_frame"],
                "adc_gain": s["adc_gain"] or None,
                "baseline": s["baseline"],
                "units": s["units"] if s["units"] is not None else "mV",
                "adc_resolution": s["adc_resolution"] or None,
                "adc_zero": s["adc_zero"],
                "initial_value": s["initial_value"],
                "block_size": s["block_size"],
                "name": name,
            }
        )
    result = {
        "header": {
            "record_name": record,
            "sampling_frequency": got["fs"],
            "counter_frequency": got["counter_frequency"],
            "base_counter_value": got["base_counter"],
            "number_of_frames": got["nsamp"] if got["nsamp"] > 0 else None,
            "base_time": time,
            "base_date": date,
        },
        "signals": signals,
        "comments": got["comments"],
    }
    if got["samples"]:
        result["samples"] = got["samples"]
    print(json.dumps(result))


if __name__ == "__main__":
    main()
