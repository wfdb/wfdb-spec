#!/usr/bin/env python3
"""Adapter for WFDB Python.

Usage:

    adapter.py record DIRECTORY RECORD
    adapter.py annotations DIRECTORY RECORD ANNOTATOR
    adapter.py write DIRECTORY < input.json

Prints what WFDB Python reads, in the form described in
tests/adapters/README.md, or writes what input.json describes with
wfdb.wrsamp or wfdb.wrann, or wfdb.write_signals for a record archive.

WFDB Python leaves some fields as None when a header file does not give
them, and applies its own defaults when it uses them. These fields are
left out, so they are not compared. Fields that WFDB Python fills in
with a value are reported as it gives them.

Multi-segment samples are read in digital units, including conversion
to the layout calibration for variable-layout records.
"""

import datetime
import inspect
import json
import os
import sys
import warnings

import numpy as np
import wfdb

# The value that represents an invalid sample in each format.
INVALID = {
    "16": -(2**15),
    "24": -(2**23),
    "32": -(2**31),
    "61": -(2**15),
    "80": -(2**7),
    "160": -(2**15),
    "212": -(2**11),
    "310": -(2**9),
    "311": -(2**9),
    "508": -(2**7),
    "516": -(2**15),
    "524": -(2**23),
}


def value(x):
    """Convert a NumPy value to a plain Python value."""
    return x.item() if hasattr(x, "item") else x


def put(target, key, x):
    if x is not None:
        target[key] = value(x)


def header_fields(h):
    out = {"record_name": h.record_name}
    put(out, "sampling_frequency", h.fs)
    put(out, "counter_frequency", h.counter_freq)
    put(out, "base_counter_value", h.base_counter)
    put(out, "number_of_frames", h.sig_len)
    out["base_time"] = h.base_time.strftime("%H:%M:%S.%f")[:-3] if h.base_time else None
    out["base_date"] = h.base_date.isoformat() if h.base_date else None
    return out


def signal_fields(h):
    names = {
        "file_name": "file_name",
        "format": "fmt",
        "samples_per_frame": "samps_per_frame",
        "skew": "skew",
        "byte_offset": "byte_offset",
        "adc_gain": "adc_gain",
        "baseline": "baseline",
        "units": "units",
        "adc_resolution": "adc_res",
        "adc_zero": "adc_zero",
        "initial_value": "init_value",
        "checksum": "checksum",
        "block_size": "block_size",
        "name": "sig_name",
    }
    signals = []
    for i in range(h.n_sig):
        s = {}
        for key, attr in names.items():
            values = getattr(h, attr, None)
            put(s, key, values[i] if values is not None else None)
        if "format" in s:
            s["format"] = int(s["format"])
        if s.get("name") == "":
            s["name"] = None
        signals.append(s)
    return signals


def read_record(path):
    h = wfdb.rdheader(path)
    result = {"header": header_fields(h)}

    if not isinstance(h, wfdb.MultiRecord):
        result["signals"] = signal_fields(h)
        modern = wfdb.read_header(path)
        for reported, signal in zip(result["signals"], modern.signals, strict=True):
            reported["adc_gain"] = signal.adc_gain
            reported["adc_resolution"] = signal.adc_res
        result["comments"] = h.comments
        formats = [str(f) for f in h.fmt or []]
        if h.n_sig and h.sig_len:
            if "0" in formats:
                r = wfdb.read_record(path, kind="digital", layout="expanded")
                result["samples"] = [
                    [
                        None if masked else int(v)
                        for v, masked in zip(
                            np.ma.getdata(sig), np.ma.getmaskarray(sig)
                        )
                    ]
                    for sig in r.signals.values
                ]
            else:
                r = wfdb.rdrecord(path, physical=False, smooth_frames=False)
                result["samples"] = [
                    [None if int(v) == INVALID.get(formats[i]) else int(v) for v in sig]
                    for i, sig in enumerate(r.e_d_signal)
                ]
        return result

    result["segments"] = [
        {"record_name": None if name == "~" else name, "length": value(n)}
        for name, n in zip(h.seg_name, h.seg_len, strict=True)
    ]
    # The signals are those of the layout segment of a variable-layout
    # record, or of the first segment of a fixed-layout record, which WFDB
    # Python gives as the record's metadata.
    r = wfdb.read_record(path, kind="digital", layout="expanded")
    result["signals"] = []
    for channel, signal in zip(r.metadata.channels, r.metadata.signals, strict=True):
        fields = {"name": signal.name or None}
        put(fields, "adc_gain", channel.logical.adc_gain)
        put(fields, "baseline", channel.logical.baseline)
        put(fields, "units", channel.logical.units)
        result["signals"].append(fields)
    result["comments"] = h.comments
    samples = []
    for values in r.signals.values:
        data = np.ma.getdata(values)
        mask = np.ma.getmaskarray(values)
        samples.append(
            [None if absent else int(v) for v, absent in zip(data, mask)]
        )
    result["samples"] = samples
    return result


def read_annotations(path, annotator):
    h = wfdb.rdheader(path)
    a = wfdb.rdann(path, annotator, return_label_elements=["label_store"])
    custom = []
    if a.custom_labels is not None:
        for _, row in a.custom_labels.iterrows():
            custom.append(
                {
                    "type": value(row["label_store"]),
                    "mnemonic": row["symbol"],
                    "description": row["description"] or None,
                }
            )
    annotations = [
        {
            "time": value(t),
            "type": value(code),
            "subtype": value(sub),
            "channel": value(chan),
            "number": value(num),
            "aux": aux or None,
        }
        for t, code, sub, chan, num, aux in zip(
            a.sample, a.label_store, a.subtype, a.chan, a.num, a.aux_note, strict=True
        )
    ]
    result = {"custom_types": custom, "annotations": annotations}
    # WFDB Python gives the record's sampling frequency when the file does
    # not give a time resolution, so only a different value is reported.
    if a.fs is not None and a.fs != h.fs:
        result["time_resolution"] = value(a.fs)
    return result


# WFDB Python reads JSON header files from the version whose write_record can
# write them. Older versions have no write_record.
READS_JSON_HEADERS = hasattr(wfdb, "write_record") and (
    "header_encoding" in inspect.signature(wfdb.write_record).parameters
)


def json_header(path):
    """Whether the record's header file is a JSON header file."""
    try:
        with open(path + ".hea", "rb") as f:
            start = f.read(64)
    except OSError:
        return False
    return start.lstrip(b"\xef\xbb\xbf").lstrip(b" \t\r\n").startswith(b"{")


def unsupported(message):
    print(message, file=sys.stderr)
    sys.exit(3)


def write(directory, given):
    if "annotations" in given:
        anns = given["annotations"]
        wfdb.wrann(
            given["record"],
            given["annotator"],
            np.array([a["time"] for a in anns]),
            label_store=np.array([a["type"] for a in anns]),
            subtype=np.array([a["subtype"] for a in anns]),
            chan=np.array([a["channel"] for a in anns]),
            num=np.array([a["number"] for a in anns]),
            aux_note=[a["aux"] or "" for a in anns],
            write_dir=directory,
        )
        return
    signals = given["signals"]
    if any(s["file_name"] != given["record"] + ".dat" for s in signals):
        unsupported("wrsamp writes every signal to RECORD.dat")
    header = given["header"]
    base_time = header.get("base_time")
    base_date = header.get("base_date")
    base_time = datetime.time.fromisoformat(base_time) if base_time else None
    base_date = datetime.date.fromisoformat(base_date) if base_date else None
    if given.get("archive"):
        # The record is written to RECORD.wfdb, with invalid samples masked
        values = np.ma.array(
            [[0 if v is None else v for v in x] for x in given["samples"]],
            mask=[[v is None for v in x] for x in given["samples"]],
            dtype=np.int64,
        ).T
        wfdb.write_signals(
            os.path.join(directory, given["record"] + ".wfdb"),
            values,
            fs=header["sampling_frequency"],
            kind="digital",
            formats=[str(s["format"]) for s in signals],
            channel_names=[s["name"] for s in signals],
            units=[s["units"] for s in signals],
            adc_gain=[s["adc_gain"] for s in signals],
            baseline=[s["baseline"] for s in signals],
            comments=given["comments"] or None,
            base_time=base_time,
            base_date=base_date,
        )
        return
    samples = np.array(
        [
            [INVALID[str(s["format"])] if v is None else v for v in values]
            for s, values in zip(signals, given["samples"], strict=True)
        ],
        dtype=np.int64,
    ).T
    wfdb.wrsamp(
        given["record"],
        fs=header["sampling_frequency"],
        units=[s["units"] for s in signals],
        sig_name=[s["name"] for s in signals],
        d_signal=samples,
        fmt=[str(s["format"]) for s in signals],
        adc_gain=[s["adc_gain"] for s in signals],
        baseline=[s["baseline"] for s in signals],
        comments=given["comments"] or None,
        base_time=base_time,
        base_date=base_date,
        write_dir=directory,
    )


def main():
    warnings.simplefilter("ignore")
    if sys.argv[1] == "write":
        try:
            write(sys.argv[2], json.load(sys.stdin))
        except Exception as e:
            print(f"{type(e).__name__}: {e}", file=sys.stderr)
            sys.exit(1)
        return
    command, directory, record, *rest = sys.argv[1:]
    path = os.path.join(directory, record)
    if not READS_JSON_HEADERS and json_header(path):
        unsupported("WFDB Python does not read JSON header files")
    try:
        if command == "annotations":
            result = read_annotations(path, rest[0])
        else:
            result = read_record(path)
    except Exception as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
