# Header Files

> This section is normative.

A header file describes a [record](../model/records.md): its fields,
its [signals](../model/signals.md) or
[segments](../model/multi-segment-records.md), and any comments. In
some sense, the header file is what defines the record. When
processing a record, the first step is to read the header file and
parse the information.

A header file is named `<record_name>.hea`, and is composed of UTF-8
encoded text. This page describes how the header file is written. The
meaning of each field, and its value when not given, are described in
the data model.

There are two types of header file:

1. Single-segment records. Their header files contain:
   - A **record line**.
   - A **signal line** for each signal.
   - Zero or more **comment lines**.
2. Multi-segment records. Their header files contain:
   - A **record line** (same as above).
   - A **segment line** for each segment.

Fields within a line are separated by whitespace, unless stated
otherwise. Empty lines are ignored.

> **To do:** Describe the `#wfdb` comment, which states the version of
> the WFDB library needed to read a header (see
> [#8](https://github.com/wfdb/wfdb-spec/discussions/8) and
> [#23](https://github.com/wfdb/wfdb-spec/issues/23)).

## Record Line

The first non-empty, non-comment line is the record line. Its fields
are, from left to right:

- **Record name**.
  - This is the first field in the record line.
- **Number of segments** [optional].
  - If present, the record is a multi-segment record containing the
    specified number of segments, and the header file contains segment
    lines rather than signal lines. A value of 1 in this field is
    legal, though unlikely to be useful. A single-segment header file
    must not include this field, even with a value of 1.
  - This field is separated from the record name by a '/', not by
    whitespace.
- **Number of signals**.
  - Note that this is not necessarily equal to the number of signal
    files, since two or more signals can share a signal file. This
    number must not be negative; a value of zero is legal, however.
- **Sampling frequency** [optional].
  - This number can be expressed in any format legal for scanf(3)
    input of floating point numbers (thus '360', '360.', '360.0', and
    '3.6e2' are all legal and equivalent).
- **Counter frequency** [optional].
  - A floating-point number, in the same format as the sampling
    frequency. A value that is not positive is treated as not given.
  - It can be present only if the sampling frequency is also present.
    This field is separated from the sampling frequency by a '/', not
    by whitespace.
- **Base counter value** [optional].
  - A floating-point number.
  - It can be present only if the counter frequency is also present.
    This field is surrounded by parentheses: '()', and is not
    separated from the previous field by whitespace.
- **Number of samples per signal** [optional].
  - It can be present only if the sampling frequency is also present.
- **Base time** [optional].
  - In `HH:MM:SS` format, using a 24-hour clock. eg. `13:05:00` and
    `13:5:0` both represent 1:05 pm.
  - It can be present only if the number of samples is also present.
- **Base date** [optional].
  - In `DD/MM/YYYY` format (e.g., `25/4/1989` is 25 April 1989).
  - It can be present only if the base time is also present.

> **To do:** Published headers also give fractional seconds in the
> base time (for example, `00:31:25.894`). Decide whether to recognise
> this. See [#27](https://github.com/wfdb/wfdb-spec/issues/27).

## Signal Lines

Each non-empty, non-comment line following the record line in a
single-segment header file contains the fields of one signal,
beginning with signal 0. Header files must contain valid signal lines
for at least as many signals as were indicated in the record line. Any
extra signal lines are to be disregarded.

From left to right in each line, the fields are:

- **File name**.
  - This is the first field in the signal line. The sum of the lengths
    of the file name and description fields is limited to 80
    characters.
- **Format**.
  - The following three optional fields, if present, are bound to the
    format field (i.e., not separated from it by whitespace).
- **Samples per frame** [optional].
  - This field is separated from the previous field by an 'x'. It is
    conventionally omitted when its value is 1.
- **Skew** [optional].
  - This field is separated from the previous field by a ':'.
- **Byte offset** [optional].
  - This field is separated from the previous field by a '+'.
- **ADC gain** [optional].
  - A floating-point number. A value of zero means that the signal is
    uncalibrated, as when the field is not given.
- **Baseline** [optional].
  - An integer.
  - It can be present only if the ADC gain is also present. This field
    is surrounded by parentheses: '()', and is not separated from the
    previous field by whitespace.
- **Units** [optional].
  - It can be present only if the ADC gain is also present. It follows
    the baseline field if that field is present, or the gain field if
    the baseline field is absent. This field is separated from the
    previous field by a '/', not by whitespace.
- **ADC resolution** [optional].
  - A value of zero is treated as not given.
  - It can be present only if the ADC gain is also present.
- **ADC zero** [optional].
  - It can be present only if the ADC resolution is also present.
- **Initial value** [optional].
  - It can be present only if the ADC zero is also present.
- **Checksum** [optional].
  - A value of zero may be used as a placeholder if the number of
    samples is unspecified.
  - It can be present only if the initial value is also present.
- **Block size** [optional].
  - It can be present only if the checksum is present.
- **Description** [optional].
  - Any text, excluding ASCII control characters, between the block
    size field and the end of the line. Whitespace between the block
    size and description fields is not considered to be part of the
    description.
  - It can be present only if the block size is present.

## Comment Lines

Comment lines may appear anywhere in a header file. The first printing
character in a comment line must be '#'. The content of comment lines
(excluding the initial #) that follow the last signal line are called
'info strings'.

## Segment Lines

Each non-empty, non-comment line following the record line in the
header file of a multi-segment record contains the fields of one
segment, beginning with segment 0. Info strings cannot be used in the
header file of a multi-segment record. The header file must contain
valid segment lines for at least as many segments as were indicated in
the record line. Any extra segment lines are to be ignored.

Each segment line contains the following fields:

- **Record name**.
  - The record name '~' identifies a null segment, which has no header
    or signal files.
- **Number of samples per signal**.
  - This field is separated from the previous field by whitespace.

In the header file of a layout segment, which has no signal files, the
signal file names are written as '~'.

## Examples

### Example 1: MIT DB Record 100

```txt
100 2 360 650000
100.dat 212 200 11 1024 995 -22131 0 MLII

100.dat 212 200 11 1024 1011 20052 0 V5

# 69 M 1085 1629 x1
# Aldomet, Inderal
```

This header specifies 2 signals each sampled at 360 Hz, each 650000
samples (slightly over 30 minutes) long. The starting time and date
were not recorded.

Both signals are stored in the same format 212 signal file: 100.dat.
The gain for each signal was the (default) 200 ADC units per millivolt
(the default physical unit), and the ADC had 11-bit resolution and an
offset such that its output was 1024 ADC units given an input exactly
in the middle of its range.

The baseline is not given explicitly, and is thus defaults to the ADC
zero value of 1024. The first samples acquired had values of 995 and
1011 (i.e., both signals began slightly below 0 VDC). The checksums of
the 650000 samples are -22131 and 20052, and I/O may be performed in
blocks of any desired size, since the block size fields are zero. The
signal descriptions specify which leads were used: MLII and V5.

Finally, the last two lines contain info strings. The first info
string specifies the sex and age of the subject and data about the
recording, and the second lists the subject’s medications.

### Example 2: Modified AHA DB Record 7001

```txt
7001 2 250 525000
d0.7001 8 100 10 0 -53 -1279 0 ECG signal 0
d1.7001 8 100 10 0 -69 15626 0 ECG signal 1
```

Each signal is kept in its own signal file, specified by its filename.
The signals are kept in 8-bit first difference format, but the
sampling rate requires that the signals be scaled down (from 12-bit to
10-bit ADC resolution) to stay within the slew rate limits imposed by
the format. Note that signal checksums (-1279 and 15626 in this
example) are derived from the reconstructed sample values, and not
from the first differences; thus they should not change if the signals
are reformatted.

### Example 3: Multi-segment Header File

```txt
multi/3 2 360 45000
100s 21600
null 1800
100s 21600
```

This header file is a sample of a multi-segment record. The first line
contains the record name ("multi"), the number of segments (there are
3), the number of signals (2; this must be the same in each segment),
the sampling frequency (360), and the total length of the record in
sample intervals (45000; this must be the sum of the segment lengths).

The second line contains the record name ("100s") of the first segment
of the record, and its length in sample intervals (21600). The third
and fourth lines contain the record names and lengths of the remaining
segments.

Note that a segment may appear more than once in a multi-segment
record, as in this sample, and that storage formats may vary between
segments. The second segment is an ordinary record named "null", whose
signals are in format 0: they have no signal file, and every sample
reads as zero. The other segments are in format 8. (A null segment
would instead be written with the record name '~'.)
