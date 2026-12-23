"""Check the JSON header schema and examples against the specification.

Every JSON example in spec/encodings/header-files-json.md must match the
schema, and give the same values as the classic example of the same
record in spec/encodings/header-files.md. Every header in VALID_CHANGES
must match the schema, and every header in INVALID must not. Needs the
jsonschema package.
"""

import copy
import json
import re
import sys
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator

from check import (
    RECORD_LINE,
    base_date,
    base_time,
    check_header,
    header_values,
    is_json,
    json_header_values,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "spec" / "schemas" / "header-2.0.schema.json"
PAGE = ROOT / "spec" / "encodings" / "header-files-json.md"
CLASSIC = ROOT / "spec" / "encodings" / "header-files.md"

VALID = {
    "wfdb_version": "2.0",
    "record_name": "rec",
    "files": [{"name": "rec.dat", "format": 16, "signals": [{"name": "II"}]}],
}


def changed(change):
    """Return VALID with one change applied."""
    header = copy.deepcopy(VALID)
    change(header)
    return header


def multi(**changes):
    """Return a valid multi-segment header with some changes."""
    header = {
        "wfdb_version": "2.0",
        "record_name": "rec",
        "number_of_frames": 10,
        "number_of_signals": 1,
        "segments": [{"record_name": "a", "length": 10}],
    }
    header.update(changes)
    return header


def signal(**fields):
    return changed(lambda h: h["files"][0]["signals"][0].update(fields))


# Headers that the classic encoding can also write, so the schema must
# accept them.
VALID_CHANGES = {
    "time with microseconds": changed(lambda h: h.update(base_time="13:05:00.000001")),
    "comment with a tab and a # in it": changed(
        lambda h: h.update(comments=["\tindented # comment"])
    ),
    "name with spaces inside": signal(name="ECG lead II"),
    "name with one character": signal(name="V"),
    "multi-segment record": multi(),
    "null segment": multi(segments=[{"length": 10}]),
}

INVALID = {
    "no version": changed(lambda h: h.pop("wfdb_version")),
    "version 1.0": changed(lambda h: h.update(wfdb_version="1.0")),
    "unknown key": changed(lambda h: h.update(x_site="A")),
    "null value": changed(lambda h: h.update(base_time=None)),
    "record name starting with a hyphen": changed(
        lambda h: h.update(record_name="-rec")
    ),
    "record name with a period": changed(lambda h: h.update(record_name="a.b")),
    "sampling frequency of 0": changed(lambda h: h.update(sampling_frequency=0)),
    "time without seconds": changed(lambda h: h.update(base_time="13:05")),
    "time with a decimal point and no digits": changed(
        lambda h: h.update(base_time="13:05:00.")
    ),
    "date without a time": changed(lambda h: h.update(base_date="1989-04-25")),
    "date as D/M/Y": changed(
        lambda h: h.update(base_time="13:05:00", base_date="25/4/1989")
    ),
    "year 0": changed(lambda h: h.update(base_time="13:05:00", base_date="0000-04-25")),
    "files and segments": changed(
        lambda h: h.update(
            number_of_frames=1, number_of_signals=1, segments=[{"length": 1}]
        )
    ),
    "segments without a number of signals": multi(number_of_signals=None),
    "segments without a number of frames": multi(number_of_frames=None),
    "file with no name": changed(lambda h: h["files"][0].pop("name")),
    "format 0 file with a name": changed(lambda h: h["files"][0].update(format=0)),
    "file name with a directory": changed(
        lambda h: h["files"][0].update(name="dir/rec.dat")
    ),
    "file name with a space": changed(lambda h: h["files"][0].update(name="a b.dat")),
    "file with no signals": changed(lambda h: h["files"][0].update(signals=[])),
    "ADC gain of 0": signal(adc_gain=0),
    "ADC resolution of 0": signal(adc_resolution=0),
    "empty units": signal(units=""),
    "units with a space": signal(units="m V"),
    "units with a control character": signal(units="mV\u0085"),
    "checksum out of range": signal(checksum=32768),
    "empty name": signal(name=""),
    "name with a line break": signal(name="a\nb"),
    "name with a control character": signal(name="I\u0007"),
    "name starting with a space": signal(name=" II"),
    "name ending with a space": signal(name="II "),
    "comment with a line break": changed(lambda h: h.update(comments=["a\nb"])),
    "comment with a carriage return": changed(lambda h: h.update(comments=["a\rb"])),
    "signal description": signal(description="II"),
}

# Keys of segments set to None above are removed.
for _header in INVALID.values():
    for _key in [k for k, v in _header.items() if v is None and k != "base_time"]:
        del _header[_key]


def classic_values(text, problems):
    """Return the values of a classic header, as check.py reads them."""
    lines = [line for line in text.splitlines() if line.strip()]
    record = RECORD_LINE.fullmatch(lines[0].strip())
    if record and record["segments"] is not None:
        header = {"record_name": record["name"]}
        if record["freq"]:
            header["sampling_frequency"] = float(record["freq"])
        header["number_of_frames"] = int(record["frames"] or 0) or None
        header["base_time"] = base_time(record["time"], problems)
        header["base_date"] = base_date(record["date"], problems)
        segments = []
        for line in lines[1:]:
            name, length = line.split()
            segments.append(
                {"record_name": None if name == "~" else name, "length": int(length)}
            )
        return {"header": header, "comments": [], "segments": segments}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "example.hea"
        path.write_text(text)
        parsed = check_header(path, problems)
        return header_values(*parsed, problems) if parsed else None


def without_unused(values):
    """Apply the sampling frequency when not given, and leave out the file
    names of format 0 signals, which are not used."""
    values["header"].setdefault("sampling_frequency", 250.0)
    for s in values.get("signals", []):
        if s["format"] == 0:
            s.pop("file_name", None)
    return values


def compare_examples(json_examples):
    """Compare each JSON example with the classic example of the same record."""
    section = CLASSIC.read_text().split("## Examples", 1)[1]
    classic = re.findall(r"```txt\n(.*?)```", section, re.DOTALL)
    if len(classic) != len(json_examples):
        return [f"{len(classic)} classic examples, but {len(json_examples)} in JSON"]
    failures = []
    for i, (text, data) in enumerate(zip(classic, json_examples, strict=True)):
        problems = []
        want = classic_values(text, problems)
        got = json_header_values(data, problems)
        if want is not None:
            want, got = without_unused(want), without_unused(got)
        if problems or want != got:
            failures.append(
                f"example {i + 1} ({data.get('record_name')}) differs from the "
                f"classic example: {problems or ''}\n  classic: {want}\n  JSON:    {got}"
            )
    return failures


def main():
    validator = Draft202012Validator(json.loads(SCHEMA.read_text()))
    Draft202012Validator.check_schema(validator.schema)
    failures = []

    examples = [
        json.loads(text)
        for text in re.findall(r"```json\n(.*?)```", PAGE.read_text(), re.DOTALL)
    ]
    if not examples:
        failures.append(f"no JSON examples found in {PAGE.name}")
    for i, example in enumerate(examples):
        errors = [e.message for e in validator.iter_errors(example)]
        if errors:
            failures.append(f"example {i + 1} does not match: {errors}")
    failures += compare_examples(examples)

    records = 0
    for path in sorted((ROOT / "tests" / "records").glob("*/*.hea")):
        if is_json(path.read_bytes()):
            records += 1
            errors = [
                e.message for e in validator.iter_errors(json.loads(path.read_text()))
            ]
            if errors:
                failures.append(
                    f"{path.parent.name}/{path.name} does not match: {errors}"
                )

    if list(validator.iter_errors(VALID)):
        failures.append("the valid base header does not match")
    for name, header in VALID_CHANGES.items():
        errors = [e.message for e in validator.iter_errors(header)]
        if errors:
            failures.append(f"rejected a valid header: {name}: {errors}")
    for name, header in INVALID.items():
        if validator.is_valid(header):
            failures.append(f"accepted an invalid header: {name}")

    for failure in failures:
        print(failure)
    if failures:
        sys.exit(1)
    print(
        f"{len(examples)} examples match the schema and the classic examples, "
        f"{records} JSON header files of the test records match the schema, "
        f"{len(VALID_CHANGES)} valid headers accepted, "
        f"{len(INVALID)} invalid headers rejected"
    )


if __name__ == "__main__":
    main()
