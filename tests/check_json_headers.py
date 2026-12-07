"""Check the JSON header schema against the examples in the specification.

Every JSON example in spec/encodings/header-files-json.md must match the
schema, and every header in INVALID must not. Needs the jsonschema
package.
"""

import copy
import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "spec" / "schemas" / "header-2.0.schema.json"
PAGE = ROOT / "spec" / "encodings" / "header-files-json.md"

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
    "time with microseconds": changed(
        lambda h: h.update(base_time="13:05:00.000001")
    ),
    "date without a time": changed(lambda h: h.update(base_date="1989-04-25")),
    "date as D/M/Y": changed(
        lambda h: h.update(base_time="13:05:00", base_date="25/4/1989")
    ),
    "files and segments": changed(
        lambda h: h.update(number_of_signals=1, segments=[{"length": 1}])
    ),
    "segments without a number of signals": {
        "wfdb_version": "2.0",
        "record_name": "rec",
        "segments": [{"record_name": "a", "length": 1}],
    },
    "file with no name": changed(lambda h: h["files"][0].pop("name")),
    "format 0 file with a name": changed(lambda h: h["files"][0].update(format=0)),
    "file name with a directory": changed(
        lambda h: h["files"][0].update(name="dir/rec.dat")
    ),
    "file with no signals": changed(lambda h: h["files"][0].update(signals=[])),
    "ADC gain of 0": changed(lambda h: h["files"][0]["signals"][0].update(adc_gain=0)),
    "ADC resolution of 0": changed(
        lambda h: h["files"][0]["signals"][0].update(adc_resolution=0)
    ),
    "units with a space": changed(
        lambda h: h["files"][0]["signals"][0].update(units="m V")
    ),
    "checksum out of range": changed(
        lambda h: h["files"][0]["signals"][0].update(checksum=32768)
    ),
    "name with a line break": changed(
        lambda h: h["files"][0]["signals"][0].update(name="a\nb")
    ),
    "comment with a line break": changed(lambda h: h.update(comments=["a\nb"])),
    "signal description": changed(
        lambda h: h["files"][0]["signals"][0].update(description="II")
    ),
}


def main():
    validator = Draft202012Validator(json.loads(SCHEMA.read_text()))
    Draft202012Validator.check_schema(validator.schema)
    failures = []

    examples = re.findall(r"```json\n(.*?)```", PAGE.read_text(), re.DOTALL)
    if not examples:
        failures.append(f"no JSON examples found in {PAGE.name}")
    for i, text in enumerate(examples):
        errors = [e.message for e in validator.iter_errors(json.loads(text))]
        if errors:
            failures.append(f"example {i + 1} does not match: {errors}")

    if list(validator.iter_errors(VALID)):
        failures.append("the valid base header does not match")
    for name, header in INVALID.items():
        if validator.is_valid(header):
            failures.append(f"accepted an invalid header: {name}")

    for failure in failures:
        print(failure)
    if failures:
        sys.exit(1)
    print(f"{len(examples)} examples match, {len(INVALID)} invalid headers rejected")


if __name__ == "__main__":
    main()
