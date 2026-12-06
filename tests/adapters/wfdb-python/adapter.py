#!/usr/bin/env python3
"""Adapter for WFDB Python.

Usage:

    adapter.py record DIRECTORY RECORD
    adapter.py annotations DIRECTORY RECORD ANNOTATOR

Prints what WFDB Python reads, in the form described in
tests/adapters/README.md.

WFDB Python leaves some fields as None when a header file does not give
them, and applies its own defaults when it uses them. These fields are
left out, so they are not compared. Fields that WFDB Python fills in
with a value are reported as it gives them.

WFDB Python can convert a variable-layout record only to physical
units. Its samples are converted back to ADC units with the ADC gains
and baselines of the layout segment.
"""

import json
import math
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
        "description": "sig_name",
    }
    signals = []
    for i in range(h.n_sig):
        s = {}
        for key, attr in names.items():
            values = getattr(h, attr, None)
            put(s, key, values[i] if values is not None else None)
        if "format" in s:
            s["format"] = int(s["format"])
        if s.get("description") == "":
            s["description"] = None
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
    # record, or of the first segment of a fixed-layout record.
    layout = wfdb.rdheader(os.path.join(os.path.dirname(path), h.seg_name[0]))
    result["signals"] = [
        {k: s[k] for k in ("adc_gain", "baseline", "units", "description") if k in s}
        for s in signal_fields(layout)
    ]
    result["comments"] = h.comments
    r = wfdb.rdrecord(path, m2s=True)
    samples = []
    for i in range(r.n_sig):
        gain, baseline = layout.adc_gain[i], layout.baseline[i]
        samples.append(
            [
                None if math.isnan(v) else round(v * gain + baseline)
                for v in r.p_signal[:, i]
            ]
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


def main():
    warnings.simplefilter("ignore")
    command, directory, record, *rest = sys.argv[1:]
    path = os.path.join(directory, record)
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
