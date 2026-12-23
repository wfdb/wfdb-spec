#!/usr/bin/env python3
"""Generate the WFDB test records and their expected values.

Each test case is a directory in `records/`, holding the files of one
or more WFDB records and an `expected.json` file that gives the values
a reader should produce. See `README.md` for the format of
`expected.json`.

The files are encoded here directly from the specification, using only
the Python standard library, so that the test records do not depend on
any WFDB implementation.

Usage:

    python3 tests/generate.py          # write the test records
    python3 tests/generate.py --check  # check that they are up to date
"""

import argparse
import filecmp
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import zlib
from fractions import Fraction
from pathlib import Path

from check import DATE, RECORD_LINE, SIGNAL_LINE, TIME

HERE = Path(__file__).resolve().parent
RECORDS = HERE / "records"
WRITES = HERE / "writes"

# The value that represents an invalid sample in each format.
INVALID = {
    16: -(2**15),
    24: -(2**23),
    32: -(2**31),
    61: -(2**15),
    80: -(2**7),
    160: -(2**15),
    212: -(2**11),
    310: -(2**9),
    311: -(2**9),
    508: -(2**7),
    516: -(2**15),
    524: -(2**23),
}

# The bits per sample of the FLAC stream of each FLAC format.
FLAC_BITS = {508: 8, 516: 16, 524: 24}

# The ADC resolution that test records write for each format.
DEFAULT_RES = {80: 8, 160: 16, 212: 12, 310: 10, 311: 10, 508: 8, 516: 16, 524: 24}

CASES = []
WRITE_CASES = []


def case(func):
    """Register a function that returns a test case."""
    CASES.append(func)
    return func


def write_case(func):
    """Register a function that returns a write test case."""
    WRITE_CASES.append(func)
    return func


# --- Encoding helpers ---------------------------------------------------


def to_int16(value):
    """Return a sum modulo 2**16 as a signed 16-bit integer."""
    value %= 2**16
    return value - 2**16 if value >= 2**15 else value


def stored(fmt, samples):
    """Replace invalid samples (None) with the value that stores them."""
    return [INVALID[fmt] if v is None else v for v in samples]


def interleave(signals, spf, nframes):
    """Return the sample stream of a file holding the given signals.

    `signals` holds the stored samples of each signal, and `spf` the
    samples per frame of each signal.
    """
    stream = []
    for frame in range(nframes):
        for samples, n in zip(signals, spf, strict=True):
            stream.extend(samples[frame * n : (frame + 1) * n])
    return stream


def encode(fmt, stream, pad311=True):
    """Encode a sample stream in one of the amplitude formats."""
    if fmt == 16:
        return struct.pack(f"<{len(stream)}h", *stream)
    if fmt == 61:
        return struct.pack(f">{len(stream)}h", *stream)
    if fmt == 32:
        return struct.pack(f"<{len(stream)}i", *stream)
    if fmt == 24:
        return b"".join((v & 0xFFFFFF).to_bytes(3, "little") for v in stream)
    if fmt == 80:
        return bytes(v + 128 for v in stream)
    if fmt == 160:
        return struct.pack(f"<{len(stream)}H", *(v + 32768 for v in stream))
    if fmt == 212:
        out = bytearray()
        for i in range(0, len(stream), 2):
            a = stream[i] & 0xFFF
            if i + 1 < len(stream):
                b = stream[i + 1] & 0xFFF
                out += bytes([a & 0xFF, (a >> 8) | ((b >> 8) << 4), b & 0xFF])
            else:
                out += bytes([a & 0xFF, a >> 8])
        return bytes(out)
    if fmt == 310:
        out = bytearray()
        for i in range(0, len(stream), 3):
            group = [v & 0x3FF for v in stream[i : i + 3]]
            if len(group) == 3:
                a, b, c = group
                w0 = (a << 1) | ((c & 0x1F) << 11)
                w1 = (b << 1) | ((c >> 5) << 11)
                out += struct.pack("<HH", w0, w1)
            elif len(group) == 2:
                out += struct.pack("<HH", group[0] << 1, group[1] << 1)
            else:
                out += struct.pack("<H", group[0] << 1)
        return bytes(out)
    if fmt == 311:
        out = bytearray()
        for i in range(0, len(stream), 3):
            group = [v & 0x3FF for v in stream[i : i + 3]]
            word = 0
            for j, v in enumerate(group):
                word |= v << (10 * j)
            data = word.to_bytes(4, "little")
            if len(group) == 1:
                data = data[:2]
            elif len(group) == 2 and not pad311:
                data = data[:3]
            out += data
        return bytes(out)
    raise ValueError(f"unsupported format {fmt}")


def encode_fmt8(signals, initial, nframes):
    """Encode signals with one sample per frame in format 8."""
    previous = list(initial)
    out = bytearray()
    for frame in range(nframes):
        for s, samples in enumerate(signals):
            diff = samples[frame] - previous[s]
            if not -128 <= diff <= 127:
                raise ValueError("difference out of range for format 8")
            out.append(diff & 0xFF)
            previous[s] = samples[frame]
    return bytes(out)


class BitWriter:
    """Write values of any width, most significant bit first."""

    def __init__(self):
        self.value = 0
        self.nbits = 0

    def write(self, value, width):
        self.value = (self.value << width) | (value & ((1 << width) - 1))
        self.nbits += width

    def bytes(self):
        pad = -self.nbits % 8
        return (self.value << pad).to_bytes((self.nbits + pad) // 8, "big")


def crc(data, poly, width):
    """Return the CRC of `data` used by FLAC frames (no reflection, init 0)."""
    top, mask = 1 << (width - 1), (1 << width) - 1
    value = 0
    for byte in data:
        value ^= byte << (width - 8)
        for _ in range(8):
            value = ((value << 1) ^ poly) if value & top else value << 1
            value &= mask
    return value


def flac_utf8(number):
    """Encode a frame number in FLAC's extended UTF-8 coding."""
    if number < 0x80:
        return bytes([number])
    n = 2
    while number >= 1 << (5 * n + 1):
        n += 1
    out = [0x80 | ((number >> (6 * i)) & 0x3F) for i in range(n - 1)]
    lead = (0xFF << (8 - n)) & 0xFF | (number >> (6 * (n - 1)))
    return bytes([lead] + out[::-1])


def encode_flac(fmt, channels, blocksize):
    """Encode a FLAC stream, with each channel's samples stored verbatim.

    The stream uses no prediction or entropy coding, so that it can be
    written with the standard library. It is still an ordinary FLAC stream,
    which any FLAC decoder reads. `blocksize` is the number of samples of
    each channel in a FLAC block, and need not match WFDB frames.
    """
    bits = FLAC_BITS[fmt]
    nchan, total = len(channels), len(channels[0])
    md5 = hashlib.md5()
    for i in range(total):
        for samples in channels:
            md5.update(samples[i].to_bytes(bits // 8, "little", signed=True))

    info = BitWriter()
    info.write(blocksize, 16)  # minimum block size
    info.write(blocksize, 16)  # maximum block size
    info.write(0, 24)  # minimum frame size, unknown
    info.write(0, 24)  # maximum frame size, unknown
    info.write(96000, 20)  # sample rate
    info.write(nchan - 1, 3)
    info.write(bits - 1, 5)
    info.write(total, 36)
    streaminfo = info.bytes() + md5.digest()
    out = bytearray(b"fLaC")
    out += bytes([0x80]) + len(streaminfo).to_bytes(3, "big") + streaminfo

    size_code = {8: 0b001, 16: 0b100, 24: 0b110}[bits]
    for number, start in enumerate(range(0, total, blocksize)):
        n = min(blocksize, total - start)
        head = BitWriter()
        head.write(0b11111111111110, 14)  # sync code
        head.write(0, 1)
        head.write(0, 1)  # fixed block size
        head.write(0b0111 if n > 256 else 0b0110, 4)  # block size at the end
        head.write(0b1011, 4)  # 96 kHz
        head.write(nchan - 1, 4)  # independent channels
        head.write(size_code, 3)
        head.write(0, 1)
        frame = bytearray(head.bytes() + flac_utf8(number))
        frame += (n - 1).to_bytes(2 if n > 256 else 1, "big")
        frame.append(crc(frame, 0x07, 8))
        body = BitWriter()
        for samples in channels:
            body.write(0, 1)
            body.write(0b000001, 6)  # verbatim subframe
            body.write(0, 1)  # no wasted bits
            for v in samples[start : start + n]:
                body.write(v, bits)
        frame += body.bytes()
        frame += crc(frame, 0x8005, 16).to_bytes(2, "big")
        out += frame
    return bytes(out)


def checksum(samples):
    return to_int16(sum(samples))


# --- Header helpers -----------------------------------------------------


def signal(
    file,
    fmt,
    samples=None,
    *,
    spf=1,
    skew=0,
    offset=0,
    gain=200.0,
    baseline=0,
    units="mV",
    res=None,
    zero=0,
    init=None,
    cksum=None,
    block=0,
    name=None,
):
    """Return a signal line and the expected fields of the signal.

    Every field is written in the signal line, so this does not test
    the values of fields that are not given.
    """
    if res is None:
        res = DEFAULT_RES.get(fmt, 12)
    if init is None:
        init = samples[0] if samples and samples[0] is not None else 0
    if cksum is None:
        cksum = checksum(stored(fmt, samples)) if fmt else 0
    spec = str(fmt)
    if spf != 1:
        spec += f"x{spf}"
    if skew:
        spec += f":{skew}"
    if offset:
        spec += f"+{offset}"
    line = (
        f"{file} {spec} {gain:g}({baseline})/{units} {res} {zero} {init} "
        f"{cksum} {block}"
    )
    if name:
        line += f" {name}"
    fields = {
        "file_name": file,
        "format": fmt,
        "samples_per_frame": spf,
        "skew": skew,
        "byte_offset": offset,
        "adc_gain": gain,
        "baseline": baseline,
        "units": units,
        "adc_resolution": res,
        "adc_zero": zero,
        "initial_value": init,
        "checksum": cksum,
        "block_size": block,
        "name": name,
    }
    return line, fields


def record_fields(
    name,
    freq=250.0,
    counter_freq=None,
    base_counter=0.0,
    frames=None,
    time=None,
    date=None,
):
    return {
        "record_name": name,
        "sampling_frequency": freq,
        "counter_frequency": freq if counter_freq is None else counter_freq,
        "base_counter_value": base_counter,
        "number_of_frames": frames,
        "base_time": time,
        "base_date": date,
    }


def header(lines):
    return ("\n".join(lines) + "\n").encode("ascii")


# --- Header file cases --------------------------------------------------


@case
def header_record_defaults():
    return {
        "description": "A record line with only a record name and number "
        "of signals: every other record field takes its default value.",
        "spec": ["spec/model/records.md#record-fields"],
        "files": {"defaults.hea": header(["defaults 0"])},
        "expected": {
            "record": "defaults",
            "header": record_fields("defaults"),
            "signals": [],
            "comments": [],
        },
    }


@case
def header_record_fields():
    return {
        "description": "A record line that gives every record field, with "
        "a fractional sampling frequency and fractional seconds.",
        "spec": [
            "spec/encodings/header-files.md#record-line",
            "spec/encodings/header-files.md#times-and-dates",
        ],
        "files": {
            "fields.hea": header(["fields 0 128.5/64(-10.5) 2000 13:05:07.25 9/4/1989"])
        },
        "expected": {
            "record": "fields",
            "header": record_fields(
                "fields",
                freq=128.5,
                counter_freq=64.0,
                base_counter=-10.5,
                frames=2000,
                time="13:05:07.250",
                date="1989-04-09",
            ),
            "signals": [],
            "comments": [],
        },
    }


@case
def header_zero_date():
    return {
        "description": "A base date of 0/0/0, which older writers used to "
        "mean that the date was not recorded.",
        "spec": ["spec/encodings/header-files.md#times-and-dates"],
        "files": {"zerodate.hea": header(["zerodate 0 360 650000 0:0:0 0/0/0"])},
        "expected": {
            "record": "zerodate",
            "header": record_fields(
                "zerodate", freq=360.0, frames=650000, time="00:00:00.000"
            ),
            "signals": [],
            "comments": [],
        },
    }


@case
def header_number_forms():
    return {
        "description": "Decimal numbers with no digits before or after the "
        "decimal point, and with an exponent. The record gives its number "
        "of frames, so the checksum of 0 is given.",
        "spec": ["spec/encodings/header-files.md#numbers"],
        "files": {
            "numforms.hea": header(
                ["numforms 1 .5/2.(-2.5E-1) 10", "~ 0 5.(3)/mV 12 0 0 0 0 a"]
            )
        },
        "expected": {
            "record": "numforms",
            "header": record_fields(
                "numforms",
                freq=0.5,
                counter_freq=2.0,
                base_counter=-0.25,
                frames=10,
            ),
            "signals": [
                {
                    "file_name": "~",
                    "format": 0,
                    "samples_per_frame": 1,
                    "skew": 0,
                    "byte_offset": 0,
                    "adc_gain": 5.0,
                    "baseline": 3,
                    "units": "mV",
                    "adc_resolution": 12,
                    "adc_zero": 0,
                    "initial_value": 0,
                    "checksum": 0,
                    "block_size": 0,
                    "name": "a",
                }
            ],
            "comments": [],
        },
    }


@case
def header_syntax():
    text = (
        "#wfdb 10.7.0\r\n"
        "\r\n"
        "  # a comment before the record line\r\n"
        "syntax\t2  100   3\r\n"
        " # a comment between signal lines\r\n"
        "syntax.dat\t16 200(0)/mV 12 0 1 6 0 first signal\r\n"
        "   \r\n"
        "syntax.dat 16 100(-5)/mmHg 16 0 -1 -6 0 second  signal\r\n"
        "  # a comment after the signal lines\r\n"
    ).encode("ascii")
    first = [1, 2, 3]
    second = [-1, -2, -3]
    return {
        "description": "Line endings with carriage returns, tabs, repeated "
        "whitespace, empty lines, a version line, comment lines in several "
        "places, and signal names with spaces in them. Readers may return "
        "the comments or not, so they are not compared.",
        "spec": [
            "spec/encodings/header-files.md#text",
            "spec/encodings/header-files.md#structure",
            "spec/encodings/header-files.md#version-line",
            "spec/encodings/header-files.md#comment-lines",
        ],
        "files": {
            "syntax.hea": text,
            "syntax.dat": encode(16, interleave([first, second], [1, 1], 3)),
        },
        "expected": {
            "record": "syntax",
            "header": record_fields("syntax", freq=100.0, frames=3),
            "signals": [
                signal("syntax.dat", 16, first, name="first signal")[1],
                {
                    **signal(
                        "syntax.dat",
                        16,
                        second,
                        gain=100.0,
                        baseline=-5,
                        units="mmHg",
                        res=16,
                    )[1],
                    "name": "second  signal",
                },
            ],
            "samples": [first, second],
        },
    }


@case
def header_info_strings():
    lines = [
        "infostrings 1 100",
        "~ 0 200 12 0 0 0 0 a",
        "#first info string",
        "#second info string, with a # in it",
        "#",
    ]
    return {
        "description": "Info strings: comment lines after the last signal "
        "line, with no whitespace before the #. The last is empty.",
        "spec": ["spec/encodings/header-files.md#comment-lines"],
        "files": {"infostrings.hea": header(lines)},
        "expected": {
            "record": "infostrings",
            "comments": [
                "first info string",
                "second info string, with a # in it",
                "",
            ],
        },
    }


@case
def header_name_whitespace():
    lines = ["descspace 1 100", "~ 0 200 12 0 0 0 0 ends with a space "]
    return {
        "description": "A signal name followed by a space, which writers "
        "must not write, and which readers remove.",
        "spec": ["spec/model/signals.md#name"],
        "files": {"descspace.hea": header(lines)},
        "expected": {
            "record": "descspace",
            "signals": [
                {"name": "ends with a space"},
            ],
        },
    }


@case
def header_signal_defaults():
    samples = [10, -20, 30, -40]
    return {
        "description": "A signal line with only a file name and format: "
        "every other signal field takes its default value.",
        "spec": ["spec/model/signals.md#signal-fields"],
        "files": {
            "sigdefaults.hea": header(["sigdefaults 1 100 4", "sigdefaults.dat 16"]),
            "sigdefaults.dat": encode(16, samples),
        },
        "expected": {
            "record": "sigdefaults",
            "header": record_fields("sigdefaults", freq=100.0, frames=4),
            "signals": [
                {
                    "file_name": "sigdefaults.dat",
                    "format": 16,
                    "samples_per_frame": 1,
                    "skew": 0,
                    "byte_offset": 0,
                    "adc_gain": None,
                    "baseline": 0,
                    "units": "mV",
                    "adc_resolution": None,
                    "adc_zero": 0,
                    "initial_value": 0,
                    "checksum": None,
                    "block_size": 0,
                    "name": None,
                }
            ],
            "comments": [],
            "samples": [samples],
        },
    }


@case
def header_partial_signal_fields():
    lines = [
        "partial 4 100",
        "~ 0 0(100)/mmHg",
        "~ 0 50 0 20",
        "~ 0 50/uV",
        "~ 0 50(-3) 8",
    ]

    def fields(**changes):
        base = {
            "file_name": "~",
            "format": 0,
            "samples_per_frame": 1,
            "skew": 0,
            "byte_offset": 0,
            "adc_gain": 50.0,
            "baseline": 0,
            "units": "mV",
            "adc_resolution": None,
            "adc_zero": 0,
            "initial_value": 0,
            "checksum": None,
            "block_size": 0,
            "name": None,
        }
        base.update(changes)
        return base

    return {
        "description": "Signal lines that give some optional fields and "
        "not others: an uncalibrated signal with a baseline and units, "
        "an ADC zero without a baseline (so the baseline and initial value "
        "equal the ADC zero), units without a baseline, and a baseline "
        "without units.",
        "spec": [
            "spec/model/signals.md#signal-fields",
            "spec/encodings/header-files.md#signal-lines",
        ],
        "files": {"partial.hea": header(lines)},
        "expected": {
            "record": "partial",
            "header": record_fields("partial", freq=100.0),
            "signals": [
                fields(adc_gain=None, baseline=100, units="mmHg"),
                fields(adc_zero=20, baseline=20, initial_value=20),
                fields(units="uV"),
                fields(baseline=-3, adc_resolution=8),
            ],
            "comments": [],
        },
    }


@case
def header_adc_resolution_defaults():
    formats = [8, 16, 24, 32, 61, 80, 160, 212, 310, 311]
    lines = [f"resdefaults {len(formats)} 100"]
    lines += [f"resdefaults_{fmt}.dat {fmt} 100" for fmt in formats]
    return {
        "description": "Signals in each format with no ADC resolution "
        "given, which is unknown whatever the format. This case has no "
        "signal files: it tests only the header.",
        "spec": ["spec/model/signals.md#adc-resolution"],
        "files": {"resdefaults.hea": header(lines)},
        "expected": {
            "record": "resdefaults",
            "header": record_fields("resdefaults", freq=100.0),
            "signals": [
                {
                    "file_name": f"resdefaults_{fmt}.dat",
                    "format": fmt,
                    "samples_per_frame": 1,
                    "skew": 0,
                    "byte_offset": 0,
                    "adc_gain": 100.0,
                    "baseline": 0,
                    "units": "mV",
                    "adc_resolution": None,
                    "adc_zero": 0,
                    "initial_value": 0,
                    "checksum": None,
                    "block_size": 0,
                    "name": None,
                }
                for fmt in formats
            ],
            "comments": [],
        },
    }


# --- Signal file cases --------------------------------------------------


def amplitude_case(fmt, signals, *, name=None, description, spec, pad311=True):
    """Return a case with signals in one file, one sample per frame."""
    name = name or f"format{fmt}"
    nframes = len(signals[0])
    stream = interleave([stored(fmt, s) for s in signals], [1] * len(signals), nframes)
    lines = [f"{name} {len(signals)} 250 {nframes}"]
    expected_signals = []
    for i, samples in enumerate(signals):
        line, fields = signal(f"{name}.dat", fmt, samples, name=f"signal {i}")
        lines.append(line)
        expected_signals.append(fields)
    return {
        "description": description,
        "spec": spec,
        "files": {
            f"{name}.hea": header(lines),
            f"{name}.dat": encode(fmt, stream, pad311=pad311),
        },
        "expected": {
            "record": name,
            "header": record_fields(name, frames=nframes),
            "signals": expected_signals,
            "comments": [],
            "samples": signals,
        },
    }


def range_signals(fmt, bits):
    """Two signals that cover the range of a format, with invalid samples."""
    low, high = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    return [
        [0, 1, -1, high, low + 1, None],
        [high - 1, None, low + 2, 100, -100, 7],
    ]


for _fmt, _bits, _what in [
    (16, 16, "16-bit two's complement, least significant byte first"),
    (24, 24, "24-bit two's complement, least significant byte first"),
    (32, 32, "32-bit two's complement, least significant byte first"),
    (61, 16, "16-bit two's complement, most significant byte first"),
    (80, 8, "8-bit offset binary"),
    (160, 16, "16-bit offset binary, least significant byte first"),
    (212, 12, "12-bit, two samples packed in 3 bytes"),
    (310, 10, "10-bit, three samples packed in two 16-bit words"),
    (311, 10, "10-bit, three samples packed in one 32-bit word"),
]:

    def _make(fmt=_fmt, bits=_bits, what=_what):
        return amplitude_case(
            fmt,
            range_signals(fmt, bits),
            description=f"Format {fmt} ({what}): two signals in one file, "
            "with the largest and smallest valid values, and invalid samples.",
            spec=[
                f"spec/encodings/signal-files.md#format-{fmt}",
                "spec/encodings/signal-files.md#invalid-samples",
                "spec/encodings/signal-files.md#layout",
            ],
        )

    _make.__name__ = f"format{_fmt}"
    case(_make)


@case
def format212_odd():
    signals = [[1, 2, 3], [-1, -2, -3], [2047, -2047, None]]
    return amplitude_case(
        212,
        signals,
        name="format212odd",
        description="Format 212 with an odd number of samples in the file "
        "(three signals, three frames), so the last sample is stored in "
        "2 bytes.",
        spec=["spec/encodings/signal-files.md#format-212"],
    )


for _fmt in (310, 311):
    for _count in (7, 8):

        def _make(fmt=_fmt, count=_count):
            samples = [(-1) ** i * (i * 37 % 500) for i in range(count)]
            left = count % 3
            return amplitude_case(
                fmt,
                [samples],
                name=f"format{fmt}end{left}",
                description=f"Format {fmt} with {left} sample"
                f"{'s' if left > 1 else ''} after the last complete group of "
                "three. The number of frames tells readers where the "
                "samples end.",
                spec=[f"spec/encodings/signal-files.md#format-{fmt}"],
            )

        _make.__name__ = f"format{_fmt}_end{_count % 3}"
        case(_make)


@case
def format311_unpadded():
    samples = [5, -5, 300, -300, 511, -511, 1, -1]
    return amplitude_case(
        311,
        [samples],
        name="format311unpadded",
        description="Format 311 with 2 samples after the last complete "
        "group, stored in 3 bytes rather than 4.",
        spec=["spec/encodings/signal-files.md#format-311"],
        pad311=False,
    )


@case
def format8():
    signals = [[100, 110, 50, -77, -77, 50], [-5, -5, -133, -6, 121, 0]]
    initial = [100, 0]
    nframes = len(signals[0])
    lines = [f"format8 2 250 {nframes}"]
    expected_signals = []
    for i, samples in enumerate(signals):
        line, fields = signal(
            "format8.dat", 8, samples, init=initial[i], name=f"signal {i}"
        )
        lines.append(line)
        expected_signals.append(fields)
    return {
        "description": "Format 8 (8-bit first differences): two signals "
        "in one file. Signal 0 has an initial value equal to its first "
        "sample. Signal 1 has an initial value of 0, so its first "
        "difference is -5.",
        "spec": ["spec/encodings/signal-files.md#format-8"],
        "files": {
            "format8.hea": header(lines),
            "format8.dat": encode_fmt8(signals, initial, nframes),
        },
        "expected": {
            "record": "format8",
            "header": record_fields("format8", frames=nframes),
            "signals": expected_signals,
            "comments": [],
            "samples": signals,
        },
    }


@case
def format0():
    lines = ["format0 2 250 4", "~ 0 200 12 0 0 0 0 a", "~ 0 200 12 0 0 0 0 b"]
    fields = []
    for name in "ab":
        fields.append(
            {
                "file_name": "~",
                "format": 0,
                "samples_per_frame": 1,
                "skew": 0,
                "byte_offset": 0,
                "adc_gain": 200.0,
                "baseline": 0,
                "units": "mV",
                "adc_resolution": 12,
                "adc_zero": 0,
                "initial_value": 0,
                "checksum": 0,
                "block_size": 0,
                "name": name,
            }
        )
    return {
        "description": "Two format 0 signals, which have no signal file. "
        "Every sample is invalid.",
        "spec": ["spec/encodings/signal-files.md#format-0"],
        "files": {"format0.hea": header(lines)},
        "expected": {
            "record": "format0",
            "header": record_fields("format0", frames=4),
            "signals": fields,
            "comments": [],
            "samples": [[None] * 4, [None] * 4],
        },
    }


def flac_case(name, fmt, signals, spf, nframes, *, description, spec):
    """Return a case with signals in one FLAC file, in blocks of 16."""
    lines = [f"{name} {len(signals)} 250 {nframes}"]
    expected_signals = []
    for i, (samples, n) in enumerate(zip(signals, spf, strict=True)):
        line, fields = signal(f"{name}.flac", fmt, samples, spf=n, name=f"signal {i}")
        lines.append(line)
        expected_signals.append(fields)
    channels = [stored(fmt, samples) for samples in signals]
    return {
        "description": description,
        "spec": spec,
        "files": {
            f"{name}.hea": header(lines),
            f"{name}.flac": encode_flac(fmt, channels, blocksize=16),
        },
        "expected": {
            "record": name,
            "header": record_fields(name, frames=nframes),
            "signals": expected_signals,
            "comments": [],
            "samples": signals,
        },
    }


for _fmt in FLAC_BITS:

    def _make(fmt=_fmt):
        bits = FLAC_BITS[fmt]
        low, high = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
        signals = [
            [0, 1, -1, high, low + 1, None] + [3 * i - 20 for i in range(14)],
            [high - 1, None, low + 2, 100, -100, 7] + [20 - 2 * i for i in range(14)],
        ]
        return flac_case(
            f"flac{fmt}",
            fmt,
            signals,
            [1, 1],
            20,
            description=f"Format {fmt} ({bits}-bit FLAC): two signals in one "
            "file, as two FLAC channels, with the largest and smallest valid "
            "values, and invalid samples. The FLAC stream has blocks of 16 "
            "samples, so the 20 frames are split between two blocks.",
            spec=[
                "spec/encodings/signal-files.md#formats-508-516-and-524",
                "spec/encodings/signal-files.md#invalid-samples",
            ],
        )

    _make.__name__ = f"flac{_fmt}"
    case(_make)


@case
def flac_samples_per_frame():
    signals = [
        [10 * i for i in range(21)],
        [-5 * i for i in range(21)],
        [i * i for i in range(21)],
    ]
    return flac_case(
        "flacspf",
        516,
        signals,
        [3, 3, 3],
        7,
        description="Format 516 with three signals of 3 samples per frame, "
        "as three FLAC channels. The FLAC stream has blocks of 16 samples, "
        "so frame 5 (samples 15 to 17 of each signal) is split between two "
        "blocks.",
        spec=[
            "spec/encodings/signal-files.md#formats-508-516-and-524",
            "spec/model/signals.md#samples-per-frame",
        ],
    )


@case
def samples_per_frame():
    slow = [10, 20, 30]
    fast = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    other = [-10, -20, -30]
    stream = interleave([slow, fast, other], [1, 4, 1], 3)
    lines = ["multifreq 3 125 3"]
    fields = []
    for samples, spf, signame in [
        (slow, 1, "slow"),
        (fast, 4, "fast"),
        (other, 1, "other"),
    ]:
        line, f = signal("multifreq.dat", 16, samples, spf=spf, name=signame)
        lines.append(line)
        fields.append(f)
    return {
        "description": "A signal with 4 samples per frame between two "
        "signals with 1, in one file.",
        "spec": [
            "spec/model/signals.md#samples-per-frame",
            "spec/encodings/signal-files.md#layout",
        ],
        "files": {"multifreq.hea": header(lines), "multifreq.dat": encode(16, stream)},
        "expected": {
            "record": "multifreq",
            "header": record_fields("multifreq", freq=125.0, frames=3),
            "signals": fields,
            "comments": [],
            "samples": [slow, fast, other],
        },
    }


@case
def skew():
    # Signal b has a skew of 2: the file holds two of its samples before
    # frame 0. Its checksum covers its first 4 samples in the file: those
    # two, and the samples of frames 0 and 1.
    before = [7, -7]
    a = [1, 2, 3, 4]
    b = [10, 20, 30, 40]
    stream = interleave([a + [0, 0], before + b], [1, 1], 6)
    lines = ["skew 2 250 4"]
    fields = []
    for samples, skew, signame in [(a, 0, "a"), (b, 2, "b")]:
        cksum = checksum((before + b)[:4]) if skew else None
        line, f = signal("skew.dat", 16, samples, skew=skew, cksum=cksum, name=signame)
        lines.append(line)
        fields.append(f)
    return {
        "description": "Two signals in one file. Signal b has a skew of 2, "
        "so its first two samples in the file come before frame 0, and the "
        "file holds two more frames than the record. The checksum of signal "
        "b covers its first four samples in the file.",
        "spec": ["spec/model/signals.md#skew"],
        "files": {"skew.hea": header(lines), "skew.dat": encode(16, stream)},
        "expected": {
            "record": "skew",
            "header": record_fields("skew", frames=4),
            "signals": fields,
            "comments": [],
            "samples": [a, b],
        },
    }


@case
def byte_offset():
    a = [1, 2, 3, 4]
    b = [10, 20, 30, 40]
    preamble = b"PREAMBLE"
    lines = ["offset 2 250 4"]
    fields = []
    for samples, signame in [(a, "a"), (b, "b")]:
        line, f = signal("offset.dat", 16, samples, offset=len(preamble), name=signame)
        lines.append(line)
        fields.append(f)
    stream = interleave([a, b], [1, 1], 4)
    return {
        "description": "Two signals in one file that starts with an 8-byte preamble.",
        "spec": ["spec/model/signals.md#byte-offset"],
        "files": {
            "offset.hea": header(lines),
            "offset.dat": preamble + encode(16, stream),
        },
        "expected": {
            "record": "offset",
            "header": record_fields("offset", frames=4),
            "signals": fields,
            "comments": [],
            "samples": [a, b],
        },
    }


def length_case(name, fmt, files, header_frames, *, description, expected_frames):
    """Return a case whose signal files hold more or fewer frames than the header.

    `files` holds the samples of the signals in each signal file, one
    signal per file unless a file holds several. `header_frames` is the
    number of frames in the record line, or None to leave it out, and
    `expected_frames` the number of frames a reader returns, or None if
    it should report an error.
    """
    record = f"{name} {sum(len(f) for f in files)} 250"
    if header_frames is not None:
        record += f" {header_frames}"
    lines = [record]
    fields = []
    data = {}
    n = 0
    for i, signals in enumerate(files):
        file = f"{name}_{i}.dat" if len(files) > 1 else f"{name}.dat"
        nframes = len(signals[0])
        for samples in signals:
            # The checksum covers the frames of the record, when it gives them
            counted = samples if header_frames is None else samples[:header_frames]
            line, f = signal(
                file, fmt, samples, cksum=checksum(stored(fmt, counted)), name=f"s{n}"
            )
            lines.append(line)
            fields.append(f)
            n += 1
        stream = interleave(
            [stored(fmt, x) for x in signals], [1] * len(signals), nframes
        )
        data[file] = encode(fmt, stream)
    expected = {
        "record": name,
        "header": record_fields(name, frames=header_frames),
        "signals": fields,
        "comments": [],
    }
    if expected_frames is None:
        expected = {
            "record": name,
            "error": "the signal file holds fewer frames than the record",
        }
    else:
        expected["samples"] = [
            samples[:expected_frames] for signals in files for samples in signals
        ]
    return {
        "description": description,
        "spec": ["spec/encodings/signal-files.md#layout"],
        "files": {f"{name}.hea": header(lines), **data},
        "expected": expected,
    }


@case
def signal_file_short_16():
    return length_case(
        "short16",
        16,
        [[[1, 2, 3], [10, 20, 30]]],
        5,
        description="The record gives 5 frames, but its format 16 signal file "
        "holds only 3. Readers should report an error.",
        expected_frames=None,
    )


@case
def signal_file_short_212():
    return length_case(
        "short212",
        212,
        [[[1, 2, 3], [10, 20, 30]]],
        5,
        description="The record gives 5 frames, but its format 212 signal file "
        "holds only 3. Readers should report an error.",
        expected_frames=None,
    )


@case
def signal_file_extra_data():
    return length_case(
        "extra",
        16,
        [[[1, 2, 3, 4, 5], [10, 20, 30, 40, 50]]],
        3,
        description="The record gives 3 frames, and its signal file holds 5. "
        "Readers ignore the data after frame 2.",
        expected_frames=3,
    )


@case
def signal_file_unknown_length():
    return length_case(
        "nolength",
        16,
        [[[1, 2, 3, 4], [10, 20, 30, 40]]],
        None,
        description="The record does not give its number of frames, so it ends "
        "where its signal file ends, after 4 frames.",
        expected_frames=4,
    )


@case
def signal_file_unknown_length_two_files():
    return length_case(
        "nolength2",
        16,
        [[[1, 2, 3, 4]], [[10, 20, 30]]],
        None,
        description="The record does not give its number of frames, and its two "
        "signal files hold 4 and 3 frames, so it ends after 3 frames.",
        expected_frames=3,
    )


# --- Multi-segment cases ------------------------------------------------


def segment_record(name, fmt, signals, signames, gains=None, baselines=None):
    """Return the files of a single-segment record, and its signal fields."""
    gains = gains or [200.0] * len(signals)
    baselines = baselines or [0] * len(signals)
    nframes = len(signals[0])
    lines = [f"{name} {len(signals)} 250 {nframes}"]
    fields = []
    for samples, signame, gain, baseline in zip(
        signals, signames, gains, baselines, strict=True
    ):
        line, f = signal(
            f"{name}.dat", fmt, samples, gain=gain, baseline=baseline, name=signame
        )
        lines.append(line)
        fields.append(f)
    stream = interleave([stored(fmt, s) for s in signals], [1] * len(signals), nframes)
    files = {f"{name}.hea": header(lines), f"{name}.dat": encode(fmt, stream)}
    return files, fields


@case
def multi_segment_fixed():
    seg0 = [[1, 2, 3], [-1, -2, -3]]
    seg1 = [[4, 5], [-4, -5]]
    files0, fields0 = segment_record("fixed_0", 16, seg0, ["I", "II"])
    files1, _ = segment_record("fixed_1", 212, seg1, ["I", "II"])
    top = header(["fixed/3 2 250 8", "fixed_0 3", "fixed_1 2", "fixed_0 3"])
    return {
        "description": "A fixed-layout record with three segments, in two "
        "formats. The first segment appears twice.",
        "spec": [
            "spec/model/multi-segment-records.md#fixed-layout",
            "spec/encodings/header-files.md#segment-lines",
        ],
        "files": {"fixed.hea": top, **files0, **files1},
        "expected": {
            "record": "fixed",
            "header": record_fields("fixed", frames=8),
            "segments": [
                {"record_name": "fixed_0", "length": 3},
                {"record_name": "fixed_1", "length": 2},
                {"record_name": "fixed_0", "length": 3},
            ],
            "signals": [
                {
                    k: v
                    for k, v in f.items()
                    if k in ("adc_gain", "baseline", "units", "name")
                }
                for f in fields0
            ],
            "comments": [],
            "samples": [[1, 2, 3, 4, 5, 1, 2, 3], [-1, -2, -3, -4, -5, -1, -2, -3]],
        },
    }


@case
def multi_segment_variable():
    layout = header(
        [
            "variable_layout 2 250 0",
            "~ 0 200(0)/mV 12 0 0 0 0 II",
            "~ 0 10(100)/mmHg 12 0 0 0 0 ABP",
        ]
    )
    # Segment 1 has the signals in the other order, with half the gain
    # and different baselines. Segment 2 is a null segment. Segment 3
    # has only II.
    files1, _ = segment_record(
        "variable_1",
        16,
        [[50, 55, None], [100, 110, 120]],
        ["ABP", "II"],
        gains=[5.0, 100.0],
        baselines=[0, 10],
    )
    files3, _ = segment_record("variable_3", 16, [[7, 8]], ["II"])
    top = header(
        [
            "variable/4 2 250 7",
            "variable_layout 0",
            "variable_1 3",
            "~ 2",
            "variable_3 2",
        ]
    )
    # Converted to the layout segment's gain and baseline:
    #   II:  (v - 10) * 200 / 100 + 0
    #   ABP: (v - 0) * 10 / 5 + 100
    return {
        "description": "A variable-layout record. Segment 1 has the signals "
        "in a different order, with different gains and baselines, and "
        "an invalid sample. Segment 2 is a null segment. Segment 3 has "
        "only one of the signals.",
        "spec": [
            "spec/model/multi-segment-records.md#variable-layout",
            "spec/model/multi-segment-records.md#null-segments",
        ],
        "files": {
            "variable.hea": top,
            "variable_layout.hea": layout,
            **files1,
            **files3,
        },
        "expected": {
            "record": "variable",
            "header": record_fields("variable", frames=7),
            "segments": [
                {"record_name": "variable_layout", "length": 0},
                {"record_name": "variable_1", "length": 3},
                {"record_name": None, "length": 2},
                {"record_name": "variable_3", "length": 2},
            ],
            "signals": [
                {"adc_gain": 200.0, "baseline": 0, "units": "mV", "name": "II"},
                {
                    "adc_gain": 10.0,
                    "baseline": 100,
                    "units": "mmHg",
                    "name": "ABP",
                },
            ],
            "comments": [],
            "samples": [
                [180, 200, 220, None, None, 7, 8],
                [200, 210, None, None, None, None, None],
            ],
        },
    }



def to_layout(value, gain, baseline, layout_gain, layout_baseline):
    """Convert a segment sample to the layout segment's ADC gain and baseline.

    The exact value is rounded to the nearest integer, with values halfway
    between two integers rounded up (towards positive infinity).
    """
    exact = (value - baseline) * Fraction(layout_gain) / Fraction(gain)
    return (exact + layout_baseline + Fraction(1, 2)).__floor__()


@case
def multi_segment_variable_rounding():
    layout = header(
        [
            "rounding_layout 2 250 0",
            "~ 0 3(0)/mV 12 0 0 0 0 II",
            "~ 0 3(1)/mV 12 0 0 0 0 V",
        ]
    )
    # A scale of 3 / 2 puts odd samples exactly halfway between two
    # integers, both above and below zero. Signal V also has different
    # baselines in the segment and the layout segment.
    ii = [1, -1, 3, -3, 2, 0]
    v = [0, -2, -4, 1, -1, 3]
    files, _ = segment_record(
        "rounding_1",
        16,
        [ii, v],
        ["II", "V"],
        gains=[2.0, 2.0],
        baselines=[0, -1],
    )
    top = header(["rounding/2 2 250 6", "rounding_layout 0", "rounding_1 6"])
    return {
        "description": "A variable-layout record whose segment converts to the "
        "layout segment's ADC gains with a scale of 3/2, so that several "
        "samples fall exactly halfway between two integers and are rounded "
        "up.",
        "spec": ["spec/model/multi-segment-records.md#variable-layout"],
        "files": {
            "rounding.hea": top,
            "rounding_layout.hea": layout,
            **files,
        },
        "expected": {
            "record": "rounding",
            "header": record_fields("rounding", frames=6),
            "segments": [
                {"record_name": "rounding_layout", "length": 0},
                {"record_name": "rounding_1", "length": 6},
            ],
            "signals": [
                {"adc_gain": 3.0, "baseline": 0, "units": "mV", "name": "II"},
                {"adc_gain": 3.0, "baseline": 1, "units": "mV", "name": "V"},
            ],
            "comments": [],
            "samples": [
                [to_layout(x, 2, 0, 3, 0) for x in ii],
                [to_layout(x, 2, -1, 3, 1) for x in v],
            ],
        },
    }

# --- Annotation cases ---------------------------------------------------


def ann_word(a, i):
    return struct.pack("<H", (a << 10) | (i & 0x3FF))


def ann_skip(delta):
    value = delta & 0xFFFFFFFF
    return ann_word(59, 0) + struct.pack("<HH", value >> 16, value & 0xFFFF)


def ann_aux(text):
    data = text.encode("ascii")
    out = ann_word(63, len(data)) + data
    return out + b"\0" if len(data) % 2 else out


def encode_annotations(annotations):
    """Encode annotations as a writer following the specification would."""
    out = bytearray()
    time = chan = num = 0
    for ann in annotations:
        delta = ann["time"] - time
        if ann["type"] == 0:
            out += ann_skip(delta - 1) + ann_word(0, 1)
        elif 0 <= delta <= 1023:
            out += ann_word(ann["type"], delta)
        else:
            out += ann_skip(delta) + ann_word(ann["type"], 0)
        time = ann["time"]
        if ann["subtype"]:
            out += ann_word(61, ann["subtype"])
        if ann["channel"] != chan:
            out += ann_word(62, ann["channel"])
            chan = ann["channel"]
        if ann["number"] != num:
            out += ann_word(60, ann["number"])
            num = ann["number"]
        if ann["aux"]:
            out += ann_aux(ann["aux"])
    return bytes(out + ann_word(0, 0))


def annotation(time, type_, subtype=0, channel=0, number=0, aux=None):
    return {
        "time": time,
        "type": type_,
        "subtype": subtype,
        "channel": channel,
        "number": number,
        "aux": aux,
    }


@case
def annotations():
    anns = [
        annotation(10, 1),
        annotation(400, 5),
        annotation(400, 28, channel=1, aux="(AFIB"),
        annotation(5000, 1, channel=1),
        annotation(5000, 1, channel=2, number=3),
        annotation(4000, 22, aux="back in time"),
        annotation(4200, 14, subtype=-1, number=-2),
        annotation(100000, 1, subtype=5, channel=255, number=127, aux="ab"),
    ]
    return {
        "description": "Annotations with times that need SKIP words "
        "(forward by more than 1023, and backward), subtypes, channels and "
        "numbers (including negative values), and auxiliary information "
        "of odd and even lengths.",
        "spec": [
            "spec/encodings/annotation-files.md#annotations",
            "spec/model/annotations.md#annotation-fields",
        ],
        "files": {
            "annrec.hea": header(["annrec 0 360 100000"]),
            "annrec.atr": encode_annotations(anns),
        },
        "expected": {
            "record": "annrec",
            "annotator": "atr",
            "time_resolution": None,
            "custom_types": [],
            "annotations": anns,
        },
    }


@case
def annotation_definitions():
    definitions = [
        annotation(0, 22, aux="## time resolution: 1000"),
        annotation(0, 22, aux="## annotation type definitions"),
        annotation(0, 22, aux="42 X Arousal"),
        annotation(0, 22, aux="43 Y "),
        annotation(0, 22, aux="## end of definitions"),
        annotation(0, 0),
    ]
    anns = [
        annotation(1, 42),
        annotation(1500, 43),
        annotation(1503, 1),
    ]
    return {
        "description": "An annotation file that gives a time resolution of "
        "1000 ticks per second for a record sampled at 250 frames per "
        "second, and defines two types, one without a description. The "
        "expected times are in ticks.",
        "spec": ["spec/encodings/annotation-files.md#definitions"],
        "files": {
            "defs.hea": header(["defs 0 250 1000"]),
            "defs.atr": encode_annotations(definitions + anns),
        },
        "expected": {
            "record": "defs",
            "annotator": "atr",
            "time_resolution": 1000.0,
            "custom_types": [
                {"type": 42, "mnemonic": "X", "description": "Arousal"},
                {"type": 43, "mnemonic": "Y", "description": None},
            ],
            "annotations": anns,
        },
    }


@case
def annotation_definition_outside_table():
    definitions = [annotation(0, 22, aux="42 CAL Calibration")]
    anns = [annotation(5, 42), annotation(10, 1), annotation(15, 42)]
    return {
        "description": "An annotation file whose only definition is a custom "
        "type that is not inside a table of definitions. WFDB C applies such "
        "definitions, and existing files, such as 12726.wabp in WFDB "
        "Python's sample data, rely on it.",
        "spec": ["spec/encodings/annotation-files.md#definitions"],
        "files": {
            "deftable.hea": header(["deftable 0 250 100"]),
            "deftable.atr": encode_annotations(definitions + anns),
        },
        "expected": {
            "record": "deftable",
            "annotator": "atr",
            "time_resolution": None,
            "custom_types": [
                {"type": 42, "mnemonic": "CAL", "description": "Calibration"},
            ],
            "annotations": anns,
        },
    }


# --- JSON header cases --------------------------------------------------


def json_number(text):
    value = float(text)
    return int(value) if value.is_integer() else value


def json_header(data):
    """Convert a classic header file to a JSON header file.

    This follows the Conversion section of JSON Header Files: fields that
    the classic header writes as a placeholder are left out, and comments
    are the info strings.
    """
    lines = [line.rstrip("\r") for line in data.decode().split("\n")]
    record = None
    signals, segments, comments = [], [], []
    for number, line in enumerate(lines):
        if line.lstrip(" \t").startswith("#"):
            done = record is not None and len(signals) == int(record["signals"])
            single = record is not None and record["segments"] is None
            if done and single and line.startswith("#"):
                if not (number == 0 and line.startswith("#wfdb")):
                    comments.append(line[1:])
            continue
        if not line.strip(" \t"):
            continue
        fields = line.strip(" \t")
        if record is None:
            record = RECORD_LINE.fullmatch(fields).groupdict()
        elif record["segments"] is not None:
            name, length = fields.split()
            segment = {} if name == "~" else {"record_name": name}
            segments.append({**segment, "length": int(length)})
        else:
            signals.append(SIGNAL_LINE.fullmatch(fields).groupdict())

    out = {"wfdb_version": "2.0", "record_name": record["name"]}
    if record["freq"] is not None:
        out["sampling_frequency"] = json_number(record["freq"])
    if record["counter"] is not None:
        out["counter_frequency"] = json_number(record["counter"])
        if record["base"] is not None:
            out["base_counter_value"] = json_number(record["base"])
    frames = int(record["frames"] or 0)
    if frames:
        out["number_of_frames"] = frames
    if record["time"] is not None:
        h, m, sec, frac = TIME.fullmatch(record["time"]).groups()
        out["base_time"] = f"{int(h):02d}:{int(m):02d}:{int(sec):02d}" + (
            f".{frac}" if frac else ""
        )
    if record["date"] is not None:
        d, m, y = (int(x) for x in DATE.fullmatch(record["date"]).groups())
        if d and m and y:
            out["base_date"] = f"{y:04d}-{m:02d}-{d:02d}"
    if record["segments"] is not None:
        out["number_of_signals"] = int(record["signals"])
        out["segments"] = segments
    elif signals:
        files = []
        for s in signals:
            fmt = int(s["format"])
            key = (s["file"], fmt, s["offset"], s["block"])
            if not files or files[-1][0] != key:
                item = {} if fmt == 0 else {"name": s["file"]}
                item["format"] = fmt
                if s["offset"] is not None:
                    item["byte_offset"] = int(s["offset"])
                if s["block"] is not None:
                    item["block_size"] = int(s["block"])
                files.append((key, {**item, "signals": []}))
            signal = {}
            if s["name"] is not None and s["name"].strip(" \t"):
                signal["name"] = s["name"].strip(" \t")
            for field, key, convert in (
                ("spf", "samples_per_frame", int),
                ("skew", "skew", int),
            ):
                if s[field] is not None:
                    signal[key] = convert(s[field])
            if s["gain"] is not None and float(s["gain"]) != 0:
                signal["adc_gain"] = json_number(s["gain"])
            for field, key in (("baseline", "baseline"), ("units", "units")):
                if s[field] is not None:
                    signal[key] = int(s[field]) if field == "baseline" else s[field]
            if s["res"] is not None and int(s["res"]) != 0:
                signal["adc_resolution"] = int(s["res"])
            for field, key in (("zero", "adc_zero"), ("init", "initial_value")):
                if s[field] is not None:
                    signal[key] = int(s[field])
            checksum = s["checksum"]
            if checksum is not None and (frames or int(checksum)):
                signal["checksum"] = int(checksum)
            files[-1][1]["signals"].append(signal)
        out["files"] = [item for _, item in files]
    if comments:
        out["comments"] = comments
    return (json.dumps(out, indent=2) + "\n").encode()


# Cases that are also given with their header files in JSON. Cases that
# test only the classic encoding, such as its syntax, are not.
JSON_CASES = [
    "header_record_defaults",
    "header_record_fields",
    "header_info_strings",
    "header_signal_defaults",
    "header_partial_signal_fields",
    "header_adc_resolution_defaults",
    "format0",
    "format16",
    "format212",
    "samples_per_frame",
    "skew",
    "byte_offset",
    "signal_file_unknown_length",
    "multi_segment_fixed",
    "multi_segment_variable",
]


def json_case(source):
    def make():
        data = source()
        files = {
            name: json_header(content) if name.endswith(".hea") else content
            for name, content in data["files"].items()
        }
        name = source.__name__.replace("_", "-")
        return {
            "description": f"The {name} case, with its header files in JSON.",
            "spec": ["spec/encodings/header-files-json.md", *data["spec"]],
            "files": files,
            "expected": data["expected"],
        }

    make.__name__ = "json_" + source.__name__
    return make


for _source in [f for f in list(CASES) if f.__name__ in JSON_CASES]:
    case(json_case(_source))
if len([f for f in CASES if f.__name__.startswith("json_")]) != len(JSON_CASES):
    raise ValueError("a case in JSON_CASES does not exist")


# --- Record archive cases -----------------------------------------------

# The date of every file in an archive, 1 January 1980, the earliest
# date that a ZIP file can give, in MS-DOS form.
ZIP_DATE = (0 << 9) | (1 << 5) | 1


def encode_zip(files, *, zip64=False):
    """Encode a ZIP file with every file stored uncompressed.

    `files` is a list of (name, content) pairs, where a name ending in
    `/` is a directory, with empty content. With `zip64`, every file and
    the end of the central directory use the ZIP64 extensions, even
    though nothing is large enough to need them.
    """
    version = 45 if zip64 else 20
    out = bytearray()
    central = bytearray()
    for name, content in files:
        encoded = name.encode("ascii")
        crc = zlib.crc32(content)
        size = len(content)
        offset = len(out)
        attributes = 0x10 if name.endswith("/") else 0
        if zip64:
            local_extra = struct.pack("<HHQQ", 1, 16, size, size)
            central_extra = struct.pack("<HHQQQ", 1, 24, size, size, offset)
            size32 = offset32 = 0xFFFFFFFF
        else:
            local_extra = central_extra = b""
            size32, offset32 = size, offset
        out += struct.pack(
            "<IHHHHHIIIHH",
            0x04034B50,
            version,
            0,
            0,
            0,
            ZIP_DATE,
            crc,
            size32,
            size32,
            len(encoded),
            len(local_extra),
        )
        out += encoded + local_extra + content
        central += struct.pack(
            "<IHHHHHHIIIHHHHHII",
            0x02014B50,
            version,
            version,
            0,
            0,
            0,
            ZIP_DATE,
            crc,
            size32,
            size32,
            len(encoded),
            len(central_extra),
            0,
            0,
            0,
            attributes,
            offset32,
        )
        central += encoded + central_extra
    start = len(out)
    out += central
    count = len(files)
    if zip64:
        end64 = len(out)
        out += struct.pack(
            "<IQHHIIQQQQ",
            0x06064B50,
            44,
            version,
            version,
            0,
            0,
            count,
            count,
            len(central),
            start,
        )
        out += struct.pack("<IIQI", 0x07064B50, 0, end64, 1)
        out += struct.pack(
            "<IHHHHIIH", 0x06054B50, 0, 0, 0xFFFF, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0
        )
    else:
        out += struct.pack(
            "<IHHHHIIH", 0x06054B50, 0, 0, count, count, len(central), start, 0
        )
    return bytes(out)


def archive_case(data, *, description, spec, extra=(), zip64=False):
    """Put the files of a case in a record archive named after its record."""
    expected = data["expected"]
    record = expected["record"]
    files = list(data["files"].items()) + list(extra)
    return {
        "description": description,
        "spec": spec,
        "files": {f"{record}.wfdb": encode_zip(files, zip64=zip64)},
        "expected": {**expected, "record": f"{record}.wfdb"},
    }


def archive_record(name):
    return amplitude_case(16, range_signals(16, 16), name=name, description="", spec=[])


@case
def archive():
    return archive_case(
        archive_record("archive"),
        description="A record in a record archive: its header file and a "
        "format 16 signal file, stored uncompressed.",
        spec=["spec/encodings/record-archives.md#contents"],
    )


@case
def archive_multi_segment():
    return archive_case(
        multi_segment_variable(),
        description="The variable-layout record of multi-segment-variable "
        "in a record archive, with the header files of the record, its "
        "layout segment and its segments, and their signal files.",
        spec=["spec/encodings/record-archives.md#contents"],
    )


@case
def archive_annotations():
    return archive_case(
        annotations(),
        description="The annotation file of the annotations case, read from "
        "a record archive that holds it with its record.",
        spec=["spec/encodings/record-archives.md#contents"],
    )


@case
def archive_extra_files():
    other = header(["archive_extra 1 500 2", "other.dat 16 100 16 0 0 0 0 x"])
    return archive_case(
        archive_record("archive_extra"),
        description="A record archive that also holds files that readers "
        "must ignore: a text file, and directories with files in them, one "
        "of them a header file with the record's name.",
        spec=["spec/encodings/record-archives.md#contents"],
        extra=[
            ("README.txt", b"Not part of the record.\n"),
            ("__MACOSX/", b""),
            ("__MACOSX/._archive_extra.hea", bytes(range(32))),
            ("old/", b""),
            ("old/archive_extra.hea", other),
        ],
    )


@case
def archive_zip64():
    return archive_case(
        archive_record("archive_zip64"),
        description="A record archive that uses the ZIP64 extensions for "
        "every file and for the end of its central directory.",
        spec=["spec/encodings/record-archives.md#format"],
        zip64=True,
    )


# --- Write cases --------------------------------------------------------

# Each write case gives what a writer is asked to write, in the form of
# expected.json. A writer passes it by writing files that follow the
# specification and hold those values, or, for a case with an error, by
# refusing to write them.


def write_signal(fmt, gain=200.0, baseline=0, units="mV", name=None, file=None):
    return {
        "file_name": file or "rec.dat",
        "format": fmt,
        "adc_gain": gain,
        "baseline": baseline,
        "units": units,
        "name": name,
    }


def write_record(
    description, spec, signals, samples, *, record="rec", header=None, **extra
):
    return {
        "description": description,
        "spec": spec,
        "record": record,
        "header": {"sampling_frequency": 250.0, **(header or {})},
        "signals": signals,
        "comments": extra.pop("comments", []),
        "samples": samples,
        **extra,
    }


def range_samples(fmt, bits):
    """The largest and smallest values a format stores, and an invalid sample."""
    top = 2 ** (bits - 1) - 1
    return [0, top, -top, 1, -1, None, 100 % top]


def write_amplitude_case(fmt, bits):
    samples = range_samples(fmt, bits)
    return write_record(
        f"One signal in format {fmt}, with the largest and smallest values "
        "the format stores, and an invalid sample.",
        [f"spec/encodings/signal-files.md#format-{fmt}"],
        [write_signal(fmt, name="I")],
        [samples],
    )


@write_case
def write_format16():
    case = write_record(
        "Two signals in format 16, with different gains, baselines and units, "
        "the largest and smallest values, and an invalid sample.",
        ["spec/encodings/signal-files.md#format-16", "spec/model/signals.md"],
        [
            write_signal(16, 200.0, 0, "mV", "II"),
            write_signal(16, 1000.0, -5, "mmHg", "ABP"),
        ],
        [
            [0, 32767, -32767, 10, None, -10],
            [-5, 995, 5, -32767, 32767, 0],
        ],
    )
    return case


@write_case
def write_archive():
    case = write_record(
        "Two signals in format 16, in a record archive.",
        ["spec/encodings/record-archives.md", "spec/conformance.md#writers"],
        [
            write_signal(16, 200.0, 0, "mV", "II"),
            write_signal(16, 1000.0, -5, "mmHg", "ABP"),
        ],
        [[0, 32767, -32767, 10, None, -10], [-5, 995, 5, -32767, 32767, 0]],
        archive=True,
    )
    return case


@write_case
def write_format24():
    return write_amplitude_case(24, 24)


@write_case
def write_format32():
    return write_amplitude_case(32, 32)


@write_case
def write_format80():
    return write_amplitude_case(80, 8)


@write_case
def write_format212():
    return write_record(
        "One signal in format 212, with an odd number of samples, the largest "
        "and smallest values the format stores, and an invalid sample.",
        ["spec/encodings/signal-files.md#format-212"],
        [write_signal(212, name="I")],
        [[0, 2047, -2047, 1, None]],
    )


@write_case
def write_format212_two_signals():
    return write_record(
        "Two signals in format 212, in one signal file.",
        ["spec/encodings/signal-files.md#format-212"],
        [write_signal(212, name="I"), write_signal(212, name="II")],
        [[0, 2047, -2047, 5], [-1, 1, None, 7]],
    )


@write_case
def write_record_fields():
    return write_record(
        "A base time with milliseconds, a base date, a sampling frequency "
        "that is not an integer, and signal names with spaces.",
        [
            "spec/model/records.md#record-fields",
            "spec/encodings/header-files.md#times-and-dates",
            "spec/model/signals.md#name",
        ],
        [write_signal(16, name="ECG lead II"), write_signal(16, name="ECG V5")],
        [[1, 2, 3], [4, 5, 6]],
        header={
            "sampling_frequency": 128.5,
            "base_time": "13:05:00.250",
            "base_date": "1994-12-09",
        },
    )


@write_case
def write_info_strings():
    return write_record(
        "Comments, written as info strings, including one with spaces at the "
        "start and a # in it.",
        ["spec/encodings/header-files.md#comment-lines"],
        [write_signal(16, name="I")],
        [[1, 2, 3]],
        comments=["Age: 58  Sex: M", "  indented, with a # in it", "last"],
    )


@write_case
def write_annotations():
    anns = [
        annotation(10, 1),
        annotation(400, 5),
        annotation(400, 28, channel=1, aux="(AFIB"),
        annotation(5000, 1, channel=1),
        annotation(5000, 1, channel=2, number=3),
        annotation(5200, 14, subtype=2),
        annotation(100000, 1, subtype=5, channel=255, number=127, aux="ab"),
    ]
    return {
        "description": "Annotations with times more than 1023 apart, subtypes, "
        "channels and numbers, and auxiliary information of odd and even "
        "lengths.",
        "spec": [
            "spec/encodings/annotation-files.md#annotations",
            "spec/model/annotations.md#annotation-fields",
        ],
        "record": "rec",
        "annotator": "atr",
        "annotations": anns,
    }


@write_case
def write_annotations_negative_fields():
    return {
        "description": "Annotations with negative subtypes and numbers, which "
        "are stored as signed 8-bit integers.",
        "spec": ["spec/encodings/annotation-files.md#num-chn-and-sub"],
        "record": "rec",
        "annotator": "atr",
        "annotations": [
            annotation(10, 1, subtype=-1),
            annotation(20, 1, number=-2),
            annotation(30, 14, subtype=-128, number=-128),
        ],
    }


def reject_case(description, spec, error, **changes):
    case = write_record(
        description, spec, [write_signal(16, name="I")], [[1, 2, 3]]
    )
    for key, value in changes.items():
        if key == "record":
            case["signals"][0]["file_name"] = value + ".dat"
        if key in ("units", "name"):
            case["signals"][0][key] = value
        elif key == "sampling_frequency":
            case["header"][key] = value
        else:
            case[key] = value
    case["error"] = error
    return case


RECORD_NAMES = "spec/model/records.md#record-names"


@write_case
def write_reject_name_hyphen():
    return reject_case(
        "A record name that starts with a hyphen.",
        [RECORD_NAMES],
        "a record name must not start with a hyphen",
        record="-rec",
    )


@write_case
def write_reject_name_long():
    return reject_case(
        "A record name of 51 characters.",
        [RECORD_NAMES],
        "a record name must be at most 50 characters long",
        record="r" * 51,
    )


@write_case
def write_reject_name_non_ascii():
    return reject_case(
        "A record name with a letter that is not ASCII.",
        [RECORD_NAMES],
        "a record name must contain only ASCII letters, digits, _ and -",
        record="r\u00e9c",
    )


@write_case
def write_reject_sampling_frequency():
    return reject_case(
        "A sampling frequency of 0.",
        ["spec/model/records.md#sampling-frequency"],
        "the sampling frequency must be greater than zero",
        sampling_frequency=0.0,
    )


@write_case
def write_reject_units_empty():
    return reject_case(
        "Empty units.",
        ["spec/model/signals.md#units"],
        "units must not be empty",
        units="",
    )


@write_case
def write_reject_units_space():
    return reject_case(
        "Units with a space.",
        ["spec/model/signals.md#units"],
        "units must not contain whitespace",
        units="m V",
    )


@write_case
def write_reject_signal_name_control():
    return reject_case(
        "A signal name with a control character.",
        ["spec/model/signals.md#name"],
        "a signal name must not contain control characters",
        name="I\u0007",
    )


@write_case
def write_reject_comment_line_break():
    return reject_case(
        "A comment with a line break, which cannot be written as one comment "
        "line.",
        ["spec/encodings/header-files.md#comment-lines"],
        "a comment cannot contain a line break",
        comments=["first line\nsecond line"],
    )


@write_case
def write_reject_annotation_code():
    return {
        "description": "An annotation of type 50, a reserved code.",
        "spec": ["spec/encodings/annotation-files.md#words"],
        "record": "rec",
        "annotator": "atr",
        "annotations": [annotation(10, 1), annotation(20, 50)],
        "error": "codes 50 to 58 are reserved",
    }


# --- Features -----------------------------------------------------------

# The features of the specification that the test cases cover, with a
# title and the section that describes each. The implementation report
# groups the results of the test cases by feature.
FEATURES = {
    "header-syntax": ("Header file syntax", "spec/encodings/header-files.md#structure"),
    "default-values": (
        "Values of fields not given",
        "spec/model/signals.md#signal-fields",
    ),
    "record-fields": (
        "Counter frequency and base counter value",
        "spec/model/records.md#record-fields",
    ),
    "base-time-and-date": (
        "Base time and date",
        "spec/encodings/header-files.md#times-and-dates",
    ),
    "info-strings": ("Info strings", "spec/encodings/header-files.md#comment-lines"),
    "signal-names": ("Signal names", "spec/model/signals.md#name"),
    "format-0": ("Format 0", "spec/encodings/signal-files.md#format-0"),
    "format-8": ("Format 8", "spec/encodings/signal-files.md#format-8"),
    "format-16": ("Format 16", "spec/encodings/signal-files.md#format-16"),
    "format-24": ("Format 24", "spec/encodings/signal-files.md#format-24"),
    "format-32": ("Format 32", "spec/encodings/signal-files.md#format-32"),
    "format-61": ("Format 61", "spec/encodings/signal-files.md#format-61"),
    "format-80": ("Format 80", "spec/encodings/signal-files.md#format-80"),
    "format-160": ("Format 160", "spec/encodings/signal-files.md#format-160"),
    "format-212": ("Format 212", "spec/encodings/signal-files.md#format-212"),
    "format-310": ("Format 310", "spec/encodings/signal-files.md#format-310"),
    "format-311": ("Format 311", "spec/encodings/signal-files.md#format-311"),
    "format-flac": (
        "Formats 508, 516 and 524 (FLAC)",
        "spec/encodings/signal-files.md#formats-508-516-and-524",
    ),
    "invalid-samples": (
        "Invalid samples",
        "spec/encodings/signal-files.md#invalid-samples",
    ),
    "samples-per-frame": (
        "Multiple samples per frame",
        "spec/model/signals.md#samples-per-frame",
    ),
    "skew": ("Skew", "spec/model/signals.md#skew"),
    "byte-offset": ("Byte offset", "spec/model/signals.md#byte-offset"),
    "record-length": (
        "Signal files longer or shorter than the record",
        "spec/encodings/signal-files.md#layout",
    ),
    "fixed-layout": (
        "Multi-segment records, fixed layout",
        "spec/model/multi-segment-records.md#fixed-layout",
    ),
    "variable-layout": (
        "Multi-segment records, variable layout",
        "spec/model/multi-segment-records.md#variable-layout",
    ),
    "null-segments": (
        "Null segments",
        "spec/model/multi-segment-records.md#null-segments",
    ),
    "annotations": ("Annotation files", "spec/encodings/annotation-files.md"),
    "annotation-definitions": (
        "Annotation time resolution and custom types",
        "spec/encodings/annotation-files.md#definitions",
    ),
    "json-headers": ("JSON header files", "spec/encodings/header-files-json.md"),
    "record-archives": ("Record archives", "spec/encodings/record-archives.md"),
}

# The features that each test case covers.
CASE_FEATURES = {
    "header-record-defaults": ["default-values"],
    "header-record-fields": ["record-fields", "base-time-and-date"],
    "header-zero-date": ["base-time-and-date"],
    "header-number-forms": ["header-syntax"],
    "header-syntax": ["header-syntax"],
    "header-info-strings": ["info-strings"],
    "header-name-whitespace": ["signal-names"],
    "header-signal-defaults": ["default-values"],
    "header-partial-signal-fields": ["default-values"],
    "header-adc-resolution-defaults": ["default-values"],
    "format16": ["format-16", "invalid-samples"],
    "format24": ["format-24", "invalid-samples"],
    "format32": ["format-32", "invalid-samples"],
    "format61": ["format-61", "invalid-samples"],
    "format80": ["format-80", "invalid-samples"],
    "format160": ["format-160", "invalid-samples"],
    "format212": ["format-212", "invalid-samples"],
    "format310": ["format-310", "invalid-samples"],
    "format311": ["format-311", "invalid-samples"],
    "format212-odd": ["format-212", "invalid-samples"],
    "format310-end1": ["format-310"],
    "format310-end2": ["format-310"],
    "format311-end1": ["format-311"],
    "format311-end2": ["format-311"],
    "format311-unpadded": ["format-311"],
    "format8": ["format-8"],
    "format0": ["format-0"],
    "flac508": ["format-flac", "invalid-samples"],
    "flac516": ["format-flac", "invalid-samples"],
    "flac524": ["format-flac", "invalid-samples"],
    "flac-samples-per-frame": ["format-flac", "samples-per-frame"],
    "samples-per-frame": ["samples-per-frame"],
    "skew": ["skew"],
    "byte-offset": ["byte-offset"],
    "signal-file-short-16": ["record-length"],
    "signal-file-short-212": ["record-length"],
    "signal-file-extra-data": ["record-length"],
    "signal-file-unknown-length": ["record-length"],
    "signal-file-unknown-length-two-files": ["record-length"],
    "multi-segment-fixed": ["fixed-layout"],
    "multi-segment-variable": ["variable-layout", "null-segments"],
    "multi-segment-variable-rounding": ["variable-layout"],
    "annotations": ["annotations"],
    "annotation-definitions": ["annotation-definitions"],
    "annotation-definition-outside-table": ["annotation-definitions"],
    "archive": ["record-archives"],
    "archive-multi-segment": ["record-archives"],
    "archive-annotations": ["record-archives"],
    "archive-extra-files": ["record-archives"],
    "archive-zip64": ["record-archives"],
}
# The JSON versions of cases test only JSON header files, so that an
# implementation that does not read them still supports the features of
# the classic cases.
for _name in JSON_CASES:
    CASE_FEATURES["json-" + _name.replace("_", "-")] = ["json-headers"]


# The writing features that the write cases cover.
WRITE_FEATURES = {
    "write-header": (
        "Header files",
        "spec/encodings/header-files.md",
    ),
    "write-base-time-and-date": (
        "Base time and date",
        "spec/encodings/header-files.md#times-and-dates",
    ),
    "write-info-strings": (
        "Info strings",
        "spec/encodings/header-files.md#comment-lines",
    ),
    "write-format-16": ("Format 16", "spec/encodings/signal-files.md#format-16"),
    "write-format-24": ("Format 24", "spec/encodings/signal-files.md#format-24"),
    "write-format-32": ("Format 32", "spec/encodings/signal-files.md#format-32"),
    "write-format-80": ("Format 80", "spec/encodings/signal-files.md#format-80"),
    "write-format-212": ("Format 212", "spec/encodings/signal-files.md#format-212"),
    "write-invalid-samples": (
        "Invalid samples",
        "spec/encodings/signal-files.md#invalid-samples",
    ),
    "write-annotations": ("Annotation files", "spec/encodings/annotation-files.md"),
    "write-archives": ("Record archives", "spec/encodings/record-archives.md"),
    "write-refusals": (
        "Refusing values the specification does not allow",
        "spec/conformance.md#writers",
    ),
}

WRITE_CASE_FEATURES = {
    "write-format16": ["write-header", "write-format-16", "write-invalid-samples"],
    "write-format24": ["write-format-24", "write-invalid-samples"],
    "write-format32": ["write-format-32", "write-invalid-samples"],
    "write-format80": ["write-format-80", "write-invalid-samples"],
    "write-format212": ["write-format-212", "write-invalid-samples"],
    "write-format212-two-signals": ["write-format-212", "write-invalid-samples"],
    "write-record-fields": ["write-header", "write-base-time-and-date"],
    "write-info-strings": ["write-info-strings"],
    "write-annotations": ["write-annotations"],
    "write-annotations-negative-fields": ["write-annotations"],
    "write-archive": ["write-archives"],
    "write-reject-name-hyphen": ["write-refusals"],
    "write-reject-name-long": ["write-refusals"],
    "write-reject-name-non-ascii": ["write-refusals"],
    "write-reject-sampling-frequency": ["write-refusals"],
    "write-reject-units-empty": ["write-refusals"],
    "write-reject-units-space": ["write-refusals"],
    "write-reject-signal-name-control": ["write-refusals"],
    "write-reject-comment-line-break": ["write-refusals"],
    "write-reject-annotation-code": ["write-refusals"],
}


# --- Main ---------------------------------------------------------------


def write(directory):
    for func in CASES:
        name = func.__name__.replace("_", "-")
        data = func()
        features = CASE_FEATURES[name]
        if not set(features) <= set(FEATURES):
            raise ValueError(f"{name}: unknown features {features}")
        path = directory / name
        path.mkdir(parents=True)
        for filename, content in data["files"].items():
            (path / filename).write_bytes(content)
        expected = {
            "description": data["description"],
            "spec": data["spec"],
            "features": features,
            **data["expected"],
        }
        with open(path / "expected.json", "w") as f:
            json.dump(expected, f, indent=2)
            f.write("\n")


def write_writes(directory):
    for func in WRITE_CASES:
        name = func.__name__.replace("_", "-")
        data = func()
        features = WRITE_CASE_FEATURES[name]
        if not set(features) <= set(WRITE_FEATURES):
            raise ValueError(f"{name}: unknown features {features}")
        path = directory / name
        path.mkdir(parents=True)
        data = {
            "description": data.pop("description"),
            "spec": data.pop("spec"),
            "features": features,
            **data,
        }
        with open(path / "input.json", "w") as f:
            json.dump(data, f, indent=2)
            f.write("\n")


def same_tree(a, b):
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, cmp.common_files, shallow=False)
    if mismatch or errors:
        return False
    return all(same_tree(a / d, b / d) for d in cmp.common_dirs)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="check that the records are up to date"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "records"
        write(out)
        writes = Path(tmp) / "writes"
        write_writes(writes)
        if args.check:
            for generated, path in ((out, RECORDS), (writes, WRITES)):
                if not path.exists() or not same_tree(generated, path):
                    sys.exit(
                        f"tests/{path.name} is out of date: run tests/generate.py"
                    )
            print(
                f"{len(CASES)} test cases and {len(WRITE_CASES)} write cases "
                "are up to date"
            )
            return
        for generated, path in ((out, RECORDS), (writes, WRITES)):
            shutil.rmtree(path, ignore_errors=True)
            shutil.copytree(generated, path)
    print(
        f"Wrote {len(CASES)} test cases to {RECORDS.relative_to(HERE.parent)} "
        f"and {len(WRITE_CASES)} write cases to {WRITES.relative_to(HERE.parent)}"
    )


if __name__ == "__main__":
    main()
