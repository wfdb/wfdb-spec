"""Check files that a writer wrote against the specification.

`report.py` uses this to test writers. It reads header, signal and
annotation files directly from the specification, using only the Python
standard library, so that the check does not depend on any WFDB
implementation. It reads only what the write cases need: single-segment
records, and the formats that the write cases use, in a directory or a
record archive.

Each function returns what it read, in the form of `expected.json`, and
a list of the ways in which the files do not follow the specification.
"""

import contextlib
import json
import re
import struct
import tempfile
import zipfile
from pathlib import Path

# A record name, from spec/model/records.md#record-names.
RECORD_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,49}")

# Numbers and times, from spec/encodings/header-files.md.
INTEGER = r"-?\d+"
NUMBER = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"

RECORD_LINE = re.compile(
    rf"(?P<name>[^\s/]+)(?:/(?P<segments>\d+))?"
    rf"[ \t]+(?P<signals>\d+)"
    rf"(?:[ \t]+(?P<freq>{NUMBER})"
    rf"(?:/(?P<counter>{NUMBER})(?:\((?P<base>{NUMBER})\))?)?"
    rf"(?:[ \t]+(?P<frames>\d+)"
    rf"(?:[ \t]+(?P<time>\S+)"
    rf"(?:[ \t]+(?P<date>\S+))?)?)?)?"
)

SIGNAL_LINE = re.compile(
    rf"(?P<file>\S+)[ \t]+(?P<format>\d+)(?:x(?P<spf>\d+))?(?::(?P<skew>\d+))?"
    rf"(?:\+(?P<offset>\d+))?"
    rf"(?:[ \t]+(?P<gain>{NUMBER})(?:\((?P<baseline>{INTEGER})\))?(?:/(?P<units>\S*))?"
    rf"(?:[ \t]+(?P<res>\d+)"
    rf"(?:[ \t]+(?P<zero>{INTEGER})"
    rf"(?:[ \t]+(?P<init>{INTEGER})"
    rf"(?:[ \t]+(?P<checksum>{INTEGER})"
    rf"(?:[ \t]+(?P<block>{INTEGER})"
    rf"(?:[ \t]+(?P<name>.*))?)?)?)?)?)?)?"
)

TIME = re.compile(r"(\d{1,2}):(\d{1,2}):(\d{1,2})(?:\.(\d*))?")
DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d+)")

# The value that represents an invalid sample in each format.
INVALID = {
    16: -(2**15),
    24: -(2**23),
    32: -(2**31),
    61: -(2**15),
    80: -(2**7),
    160: -(2**15),
    212: -(2**11),
}

# The bytes that hold each sample, for formats with whole bytes.
SAMPLE_BYTES = {16: 2, 24: 3, 32: 4, 61: 2, 80: 1, 160: 2}

CONTROL = re.compile("[\x00-\x1f\x7f-\x9f]")


# --- Header files -------------------------------------------------------


def check_header(path, problems):
    """Read a single-segment header file, and check its syntax."""
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        problems.append("the header file is not UTF-8")
        text = data.decode("utf-8", "replace")
    if not data.endswith(b"\n"):
        problems.append("the last line of the header file does not end with LF")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    lines = [line[:-1] if line.endswith("\r") else line for line in lines]

    record = None
    signals = []
    comments = []
    nsig = None
    for number, line in enumerate(lines):
        if line.lstrip(" \t").startswith("#"):
            # Info strings follow the last signal line, with # first
            if nsig is not None and len(signals) == nsig and line.startswith("#"):
                if not (number == 0 and line.startswith("#wfdb")):
                    comments.append(line[1:])
            continue
        if line.strip(" \t") == "":
            continue
        fields = line.strip(" \t")
        if record is None:
            match = RECORD_LINE.fullmatch(fields)
            if not match:
                problems.append(f"invalid record line: {line!r}")
                return None
            record = match.groupdict()
            if record["segments"] is not None:
                problems.append("the record is a multi-segment record")
                return None
            nsig = int(record["signals"])
            continue
        if len(signals) == nsig:
            problems.append(f"a line after the signal lines: {line!r}")
            continue
        match = SIGNAL_LINE.fullmatch(fields)
        if not match:
            problems.append(f"invalid signal line: {line!r}")
            return None
        signals.append(match.groupdict())
    if record is None:
        problems.append("the header file has no record line")
        return None
    if len(signals) < nsig:
        problems.append(f"{nsig} signals, but {len(signals)} signal lines")
        return None
    return record, signals, comments


def header_values(record, signals, comments, problems):
    """Return the values of a header file, and check them."""
    name = record["name"]
    if not RECORD_NAME.fullmatch(name):
        problems.append(f"invalid record name: {name!r}")
    header = {"record_name": name}
    if record["freq"] is not None:
        freq = float(record["freq"])
        if freq <= 0:
            problems.append(f"sampling frequency {record['freq']} is not above 0")
        header["sampling_frequency"] = freq
    if record["counter"] is not None:
        header["counter_frequency"] = float(record["counter"])
        if record["base"] is not None:
            header["base_counter_value"] = float(record["base"])
    frames = int(record["frames"]) if record["frames"] else 0
    header["number_of_frames"] = frames or None
    header["base_time"] = base_time(record["time"], problems)
    header["base_date"] = base_date(record["date"], problems)
    if header["base_date"] and not header["base_time"]:
        problems.append("a base date without a base time")

    out = []
    for i, s in enumerate(signals):
        fmt = int(s["format"])
        zero = int(s["zero"]) if s["zero"] is not None else 0
        gain = float(s["gain"]) if s["gain"] is not None else 0.0
        units = s["units"]
        if units is not None and (units == "" or CONTROL.search(units)):
            problems.append(f"signal {i}: invalid units {units!r}")
        name = s["name"]
        if name is not None:
            if CONTROL.search(name):
                problems.append(f"signal {i}: control character in name {name!r}")
            name = name.strip(" \t") or None
        if "/" in s["file"] or "\\" in s["file"]:
            problems.append(f"signal {i}: file name {s['file']!r} has a directory")
        if s["res"] is not None and int(s["res"]) == 0:
            res = None
        else:
            res = int(s["res"]) if s["res"] is not None else None
        out.append(
            {
                "file_name": s["file"],
                "format": fmt,
                "samples_per_frame": int(s["spf"] or 1),
                "skew": int(s["skew"] or 0),
                "byte_offset": int(s["offset"] or 0),
                "adc_gain": gain or None,
                "baseline": int(s["baseline"]) if s["baseline"] else zero,
                "units": units if units is not None else "mV",
                "adc_resolution": res,
                "adc_zero": zero,
                "initial_value": int(s["init"]) if s["init"] is not None else zero,
                # A checksum of 0 is not given if the number of frames is not
                "checksum": (
                    int(s["checksum"])
                    if s["checksum"] is not None and (frames or int(s["checksum"]))
                    else None
                ),
                "block_size": int(s["block"] or 0),
                "name": name,
            }
        )
    # Signals that share a file are consecutive, with the same format,
    # byte offset and block size.
    seen = set()
    for i, s in enumerate(out):
        if i and s["file_name"] == out[i - 1]["file_name"]:
            for key in ("format", "byte_offset", "block_size"):
                if s[key] != out[i - 1][key]:
                    problems.append(f"signal {i}: {key} differs within its file")
        elif s["file_name"] in seen and s["format"] != 0:
            problems.append(f"signal {i}: signals of a file are not consecutive")
        seen.add(s["file_name"])
    return {"header": header, "signals": out, "comments": comments}


def is_json(data):
    """Whether a header file is in JSON, from its first character."""
    return data.lstrip(b"\xef\xbb\xbf").lstrip(b" \t\r\n").startswith(b"{")


def read_header_file(path, problems):
    """Read a single-segment header file in either encoding."""
    data = path.read_bytes()
    if is_json(data):
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            problems.append(f"invalid JSON header file: {e}")
            return None
        if "segments" in parsed:
            problems.append("the record is a multi-segment record")
            return None
        return json_header_values(parsed, problems)
    parsed = check_header(path, problems)
    return header_values(*parsed, problems) if parsed else None


def json_header_values(data, problems):
    """Return the values of a JSON header file, as header_values does.

    Only what the values need is checked here. The JSON Schema in
    spec/schemas describes the rest.
    """
    header = {"record_name": data.get("record_name")}
    if not RECORD_NAME.fullmatch(header["record_name"] or ""):
        problems.append(f"invalid record name: {header['record_name']!r}")
    for key in ("sampling_frequency", "counter_frequency", "base_counter_value"):
        if key in data:
            header[key] = float(data[key])
    header["number_of_frames"] = data.get("number_of_frames")
    header["base_time"] = base_time(data.get("base_time"), problems)
    date = data.get("base_date")
    if date is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        problems.append(f"invalid base date {date!r}")
    header["base_date"] = date
    values = {"header": header, "comments": list(data.get("comments", []))}
    if "segments" in data:
        values["segments"] = [
            {"record_name": s.get("record_name"), "length": s["length"]}
            for s in data["segments"]
        ]
        return values
    out = []
    for file in data.get("files", []):
        for s in file["signals"]:
            zero = s.get("adc_zero", 0)
            signal = {
                "format": file["format"],
                "samples_per_frame": s.get("samples_per_frame", 1),
                "skew": s.get("skew", 0),
                "byte_offset": file.get("byte_offset", 0),
                "adc_gain": float(s["adc_gain"]) if "adc_gain" in s else None,
                "baseline": s.get("baseline", zero),
                "units": s.get("units", "mV"),
                "adc_resolution": s.get("adc_resolution"),
                "adc_zero": zero,
                "initial_value": s.get("initial_value", zero),
                "checksum": s.get("checksum"),
                "block_size": file.get("block_size", 0),
                "name": s.get("name"),
            }
            if "name" in file:
                signal = {"file_name": file["name"], **signal}
            out.append(signal)
    values["signals"] = out
    return values


def base_time(text, problems):
    if text is None:
        return None
    match = TIME.fullmatch(text)
    if not match:
        problems.append(f"invalid base time {text!r}")
        return None
    h, m, s, frac = match.groups()
    if int(h) > 23 or int(m) > 59 or int(s) > 59:
        problems.append(f"invalid base time {text!r}")
    ms = (frac or "").ljust(3, "0")[:3]
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}.{ms}"


def base_date(text, problems):
    if text is None:
        return None
    match = DATE.fullmatch(text)
    if not match:
        problems.append(f"invalid base date {text!r}")
        return None
    d, m, y = (int(x) for x in match.groups())
    if not (1 <= d <= 31 and 1 <= m <= 12 and y >= 1):
        problems.append(f"invalid base date {text!r}")
    return f"{y:04d}-{m:02d}-{d:02d}"


# --- Signal files -------------------------------------------------------


def decode(fmt, data, count):
    """Decode the first `count` samples of a sample stream."""
    if fmt in SAMPLE_BYTES:
        size = SAMPLE_BYTES[fmt]
        data = data[: count * size]
        if fmt == 16:
            return list(struct.unpack(f"<{len(data) // 2}h", data))
        if fmt == 61:
            return list(struct.unpack(f">{len(data) // 2}h", data))
        if fmt == 32:
            return list(struct.unpack(f"<{len(data) // 4}i", data))
        if fmt == 160:
            return [v - 32768 for v in struct.unpack(f"<{len(data) // 2}H", data)]
        if fmt == 80:
            return [b - 128 for b in data]
        out = []
        for i in range(0, len(data) - 2, 3):
            v = int.from_bytes(data[i : i + 3], "little")
            out.append(v - 2**24 if v >= 2**23 else v)
        return out
    if fmt == 212:
        out = []
        for i in range(0, len(data), 3):
            b = data[i : i + 3]
            if len(b) >= 2:
                out.append((b[0] | (b[1] & 0x0F) << 8))
            if len(b) == 3:
                out.append((b[2] | (b[1] & 0xF0) << 4))
        out = [v - 4096 if v >= 2048 else v for v in out[:count]]
        return out
    raise ValueError(f"format {fmt} is not supported by the checker")


def read_samples(directory, values, problems):
    """Read the samples of each signal from the signal files."""
    signals = values["signals"]
    frames = values["header"]["number_of_frames"]
    samples = [None] * len(signals)
    # The signals of each file, with its decoded sample stream
    groups = []
    i = 0
    while i < len(signals):
        j = i
        while j < len(signals) and signals[j]["file_name"] == signals[i]["file_name"]:
            j += 1
        group = signals[i:j]
        fmt = group[0]["format"]
        path = Path(directory) / group[0]["file_name"]
        if fmt == 0:
            groups.append((i, group, None))
        elif not path.is_file():
            problems.append(f"no signal file {group[0]['file_name']}")
            return None
        else:
            data = path.read_bytes()[group[0]["byte_offset"] :]
            groups.append((i, group, decode(fmt, data, 2**62)))
        i = j
    # Without a number of frames, the record ends with the last frame
    # that every signal file holds in full
    available = {}
    for i, group, stream in groups:
        if stream is not None:
            per_frame = sum(s["samples_per_frame"] for s in group)
            skew = max(s["skew"] for s in group)
            available[i] = len(stream) // per_frame - skew
    n = frames if frames is not None else min(available.values(), default=0)
    for i, group, stream in groups:
        if stream is None:
            for k in range(len(group)):
                samples[i + k] = [None] * n * group[k]["samples_per_frame"]
            continue
        fmt = group[0]["format"]
        spf = [s["samples_per_frame"] for s in group]
        per_frame = sum(spf)
        if available[i] < n:
            problems.append(
                f"{group[0]['file_name']} holds {available[i]} frames, "
                f"but the record has {n}"
            )
            return None
        start = 0
        for k, s in enumerate(group):
            out = []
            for frame in range(s["skew"], s["skew"] + n):
                base = frame * per_frame + start
                out.extend(stream[base : base + spf[k]])
            start += spf[k]
            # The checksum covers the first n × spf samples in the file
            file_samples = []
            for frame in range(n):
                base = frame * per_frame + sum(spf[:k])
                file_samples.extend(stream[base : base + spf[k]])
            checksum = (sum(file_samples) + 2**15) % 2**16 - 2**15
            given = s["checksum"]
            if given is not None and frames and given != checksum:
                if given % 2**16 == checksum % 2**16:
                    problems.append(
                        f"signal {i + k}: checksum {given} is not a signed "
                        f"16-bit integer (should be {checksum})"
                    )
                else:
                    problems.append(
                        f"signal {i + k}: checksum {given}, "
                        f"but the samples sum to {checksum}"
                    )
            invalid = INVALID.get(fmt)
            samples[i + k] = [None if v == invalid else v for v in out]
    return samples


def check_record_files(directory, record):
    """Read and check a record in a directory."""
    problems = []
    path = Path(directory) / f"{record}.hea"
    if not path.is_file():
        return None, [f"no header file {record}.hea"]
    values = read_header_file(path, problems)
    if values is None:
        return None, problems
    if values["header"]["record_name"] != record:
        problems.append(
            f"the record line names {values['header']['record_name']!r}, not {record!r}"
        )
    try:
        samples = read_samples(directory, values, problems)
    except ValueError as e:
        problems.append(str(e))
        samples = None
    if samples is not None:
        values["samples"] = samples
        for i, (s, signal) in enumerate(zip(values["signals"], samples, strict=True)):
            if signal and signal[0] is not None and s["format"] == 8:
                if s["initial_value"] != signal[0]:
                    problems.append(f"signal {i}: wrong initial value")
    return values, problems


def check_record(directory, record, *, archive=False, writer=True):
    """Read and check a record that a writer wrote.

    With `archive`, the record is in the record archive `<record>.wfdb`
    in `directory`, and `writer` says whether to check the archive
    against what writers must do, as well as read it.
    """
    problems = []
    with record_files(directory, record, problems, archive, writer) as path:
        if path is None:
            return None, problems
        values, more = check_record_files(path, record)
    return values, problems + more


# --- Annotation files ---------------------------------------------------


def signed8(value):
    value &= 0xFF
    return value - 256 if value >= 128 else value


def check_annotation_files(directory, record, annotator):
    """Read and check an annotation file that a writer wrote."""
    problems = []
    path = Path(directory) / f"{record}.{annotator}"
    if not path.is_file():
        return None, [f"no annotation file {record}.{annotator}"]
    data = path.read_bytes()
    annotations = []
    time = chan = num = 0
    i = 0
    ended = False
    current = None
    while i + 2 <= len(data):
        word = data[i] | data[i + 1] << 8
        i += 2
        a, value = word >> 10, word & 0x3FF
        if a == 0 and value == 0:
            ended = True
            break
        if a == 59 and value == 0:
            if i + 4 > len(data):
                problems.append("the file ends within a SKIP")
                break
            high, low = struct.unpack("<HH", data[i : i + 4])
            skip = high << 16 | low
            time += skip - 2**32 if skip >= 2**31 else skip
            i += 4
            continue
        if 50 <= a <= 58:
            problems.append(f"reserved code {a} at byte {i - 2}")
            continue
        if a in (60, 61, 62, 63):
            if current is None:
                problems.append(f"a field word before any annotation, at byte {i - 2}")
                if a == 63:
                    i += value + value % 2
                continue
            if a == 60:
                num = signed8(value)
                current["number"] = num
            elif a == 61:
                current["subtype"] = signed8(value)
            elif a == 62:
                chan = value & 0xFF
                current["channel"] = chan
            else:
                text = data[i : i + value]
                if value % 2 and data[i + value : i + value + 1] != b"\0":
                    problems.append(f"AUX padding byte is not 0, at byte {i + value}")
                i += value + value % 2
                current["aux"] = text.decode("utf-8", "replace") or None
            continue
        time += value
        current = {
            "time": time,
            "type": a,
            "subtype": 0,
            "channel": chan,
            "number": num,
            "aux": None,
        }
        annotations.append(current)
    if not ended:
        problems.append("the file does not end with an end of file word")
    # Leave out definition and null annotations, as readers do
    defining = True
    out = []
    for ann in annotations:
        if defining and ann["time"] == 0 and ann["type"] == 22 and not ann["subtype"]:
            aux = ann["aux"] or ""
            if aux.startswith("#") or aux[:1].isdigit():
                continue
        defining = False
        if ann["type"] != 0:
            out.append(ann)
    return {"annotations": out}, problems


# --- Record archives ----------------------------------------------------


def extract_archive(path, destination, problems, *, writer):
    """Extract the files of a record archive into a directory.

    Files in directories are left out, as readers ignore them. With
    `writer`, the archive is also checked against what writers must do:
    every file stored uncompressed and unencrypted, at the top level, with
    no name repeated. Returns whether the archive holds the record's
    header file.
    """
    record = path.name.removesuffix(".wfdb")
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        problems.append(f"{path.name} is not a ZIP file: {e}")
        return False
    names = set()
    with archive:
        for info in archive.infolist():
            name = info.filename
            if writer:
                if name.endswith("/"):
                    problems.append(f"{path.name} holds a directory, {name}")
                elif "/" in name:
                    problems.append(f"{path.name}: {name} is not at the top level")
                if info.compress_type != zipfile.ZIP_STORED:
                    problems.append(f"{path.name}: {name} is compressed")
                if info.flag_bits & 1:
                    problems.append(f"{path.name}: {name} is encrypted")
                if name in names:
                    problems.append(f"{path.name} holds {name} more than once")
            names.add(name)
            if "/" in name:
                continue
            try:
                (destination / name).write_bytes(archive.read(info))
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile) as e:
                problems.append(f"{path.name}: cannot read {name}: {e}")
                return False
    if f"{record}.hea" not in names:
        problems.append(f"{path.name} has no header file {record}.hea")
        return False
    return True


@contextlib.contextmanager
def record_files(directory, record, problems, archive, writer):
    """Give the directory that holds a record's files, or None."""
    if not archive:
        yield Path(directory)
        return
    path = Path(directory) / f"{record}.wfdb"
    if not path.is_file():
        problems.append(f"no record archive {record}.wfdb")
        yield None
        return
    with tempfile.TemporaryDirectory() as tmp:
        ok = extract_archive(path, Path(tmp), problems, writer=writer)
        yield Path(tmp) if ok else None


def check_annotations(directory, record, annotator, *, archive=False, writer=True):
    """Read and check an annotation file that a writer wrote."""
    problems = []
    with record_files(directory, record, problems, archive, writer) as path:
        if path is None:
            return None, problems
        values, more = check_annotation_files(path, record, annotator)
    return values, problems + more


# --- Self-test ----------------------------------------------------------

# Test records that the checker does not read, and why.
NOT_CHECKED = {
    "header-zero-date": "writers must not write a date with zeros",
}


def self_test():
    """Check that the checker reads the test records as expected.

    Every test record that the checker can read, a single-segment record
    in a format it decodes, or an annotation file, must give the expected
    values without problems.
    """
    import json
    import sys

    from report import COMPARED, differences

    here = Path(__file__).resolve().parent
    failures = checked = 0
    for case in sorted((here / "records").iterdir()):
        expected = json.loads((case / "expected.json").read_text())
        if "segments" in expected or "error" in expected or case.name in NOT_CHECKED:
            continue
        record = expected["record"]
        archive = record.endswith(".wfdb")
        options = {"archive": archive, "writer": False}
        record = record.removesuffix(".wfdb")
        if "annotations" in expected:
            got, problems = check_annotations(
                case, record, expected["annotator"], **options
            )
        elif "samples" in expected:
            if any(s["format"] not in INVALID for s in expected["signals"]):
                continue
            got, problems = check_record(case, record, **options)
        else:
            problems = []
            got = read_header_file(case / f"{record}.hea", problems)
        diffs = list(problems)
        if got is not None:
            for key in COMPARED:
                if key in expected and key in got:
                    diffs += differences(expected[key], got[key], key)
        checked += 1
        if diffs:
            failures += 1
            print(f"{case.name}: {'; '.join(diffs)}")
    if failures:
        sys.exit(f"check.py read {failures} of {checked} test records wrongly")
    print(f"check.py reads {checked} test records as expected")


if __name__ == "__main__":
    self_test()
