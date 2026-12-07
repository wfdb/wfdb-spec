# Header Files

> This section is normative.

A header file describes one [record](../model/records.md). It is named
`<record name>.hea`, and is in the same directory as the record's
signal files.

This section describes the classic encoding of header files, as text
lines. A header file can also be written in JSON, as described in
[JSON Header Files](./header-files-json.md). A header file whose first
character, after a byte order mark and whitespace, is `{` is a JSON
header file.

## Text

A header file is text, encoded in UTF-8. Writers SHOULD use only ASCII
characters, since older readers do not support others.

Lines end with a line feed (LF), which MAY be preceded by a carriage
return (CR). There is no limit on the length of a line, but writers
SHOULD keep lines to at most 255 bytes, including the line ending,
since older readers do not support longer lines.

Within a line, fields are separated by one or more spaces or tabs,
except where this section says otherwise.

## Structure

A header file contains, in this order:

1. Optionally, a [version line](#version-line).
2. A [record line](#record-line).
3. For a single-segment record, one [signal line](#signal-lines) for
   each signal. For a multi-segment record, one
   [segment line](#segment-lines) for each segment.

[Comment lines](#comment-lines) and empty lines (lines that are empty
or contain only spaces and tabs) MAY appear anywhere, and are not
counted as record, signal or segment lines.

The number of signal or segment lines MUST be at least the number of
signals or segments given in the record line. Readers MUST ignore any
further lines that are not comment lines.

## Version Line

The first line of a header file MAY be a version line: `#wfdb`,
followed by a space and a version of WFDB C, such as `#wfdb 10.7.0`.
It states that reading the record needs that version of WFDB C or
later. Readers MAY use it to report that they might not read the
record correctly. In all other respects, it is a comment line.

## Record Line

The record line has the form:

```txt
NAME[/SEGMENTS] SIGNALS [FREQ[/COUNTERFREQ[(BASECOUNTER)]] [FRAMES [TIME [DATE]]]]
```

Square brackets mark optional parts. A part in square brackets can be
present only if the part that encloses it is present. For example,
`TIME` can be present only if `FRAMES` is present.

| Part          | Field                                                        | Form                     |
| ------------- | ------------------------------------------------------------ | ------------------------ |
| `NAME`        | [Record name](../model/records.md#record-names)              | Text                     |
| `SEGMENTS`    | Number of segments                                           | Integer, at least 1      |
| `SIGNALS`     | Number of signals                                            | Integer, at least 0      |
| `FREQ`        | [Sampling frequency](../model/records.md#sampling-frequency) | [Number](#numbers)       |
| `COUNTERFREQ` | [Counter frequency](../model/records.md#counter-frequency)   | [Number](#numbers)       |
| `BASECOUNTER` | [Base counter value](../model/records.md#base-counter-value) | [Number](#numbers)       |
| `FRAMES`      | [Number of frames](../model/records.md#number-of-frames)     | Integer, at least 0      |
| `TIME`        | [Base time](../model/records.md#base-time)                   | [Time](#times-and-dates) |
| `DATE`        | [Base date](../model/records.md#base-date)                   | [Date](#times-and-dates) |

`SEGMENTS` is present if, and only if, the record is a multi-segment
record. It follows the record name after a `/`, with no whitespace.

`COUNTERFREQ` follows the sampling frequency after a `/`, and
`BASECOUNTER` follows it in parentheses, with no whitespace. Readers
MUST treat a counter frequency that is not greater than zero as not
given.

A `FRAMES` value of 0 means that the number of frames is not given.

## Signal Lines

Each signal line describes one [signal](../model/signals.md), starting
with signal 0. It has the form:

```txt
FILE FORMAT[xSPF][:SKEW][+OFFSET] [GAIN[(BASELINE)][/UNITS] [RES [ZERO [INIT [CHECKSUM [BLOCK [NAME]]]]]]]
```

| Part       | Field                                                      | Form                |
| ---------- | ---------------------------------------------------------- | ------------------- |
| `FILE`     | [File name](../model/signals.md#file-name)                 | Text                |
| `FORMAT`   | [Format](../model/signals.md#format)                       | Integer             |
| `SPF`      | [Samples per frame](../model/signals.md#samples-per-frame) | Integer, at least 1 |
| `SKEW`     | [Skew](../model/signals.md#skew)                           | Integer, at least 0 |
| `OFFSET`   | [Byte offset](../model/signals.md#byte-offset)             | Integer, at least 0 |
| `GAIN`     | [ADC gain](../model/signals.md#adc-gain)                   | [Number](#numbers)  |
| `BASELINE` | [Baseline](../model/signals.md#baseline)                   | Integer             |
| `UNITS`    | [Units](../model/signals.md#units)                         | Text                |
| `RES`      | [ADC resolution](../model/signals.md#adc-resolution)       | Integer, at least 0 |
| `ZERO`     | [ADC zero](../model/signals.md#adc-zero)                   | Integer             |
| `INIT`     | [Initial value](../model/signals.md#initial-value)         | Integer             |
| `CHECKSUM` | [Checksum](../model/signals.md#checksum)                   | Integer             |
| `BLOCK`    | [Block size](../model/signals.md#block-size)               | Integer             |
| `NAME`     | [Name](../model/signals.md#name)                           | Text                |

`SPF`, `SKEW` and `OFFSET` follow the format with no whitespace, after
`x`, `:` and `+`. `BASELINE` follows the gain in parentheses, and
`UNITS` follows the gain (or the baseline, if present) after a `/`,
with no whitespace.

`NAME` is the rest of the line after the block size, and can contain
spaces.

Some values mean that a field is not given:

- A `GAIN` of 0 means that the signal is uncalibrated. A writer that
  needs to write a baseline or units for an uncalibrated signal writes
  a gain of 0.
- A `RES` of 0 means that the ADC resolution is not given.
- A `CHECKSUM` of 0, in a record whose number of frames is not given,
  means that the checksum is not given.

For signals that have no signal file, such as those in
[format 0](./signal-files.md#format-0), writers SHOULD write `~` as
the file name.

For compatibility with older readers, the file name and signal name
together SHOULD be at most 80 characters long.

## Segment Lines

Each segment line describes one
[segment](../model/multi-segment-records.md), starting with segment 0.
It has the form:

```txt
NAME LENGTH
```

`NAME` is the record name of the segment, or `~` for a null segment.
`LENGTH` is the length of the segment in frames, an integer of at
least 0.

## Comment Lines

A comment line is a line whose first character, other than spaces and
tabs, is `#`. The text after the `#` is a
[comment](../model/records.md#comments) of the record.

Comment lines that follow the last signal line of a single-segment
record, and that start with `#` with no whitespace before it, are
called **info strings**. Writers SHOULD write the comments of a record
as info strings. Readers MAY ignore other comment lines.

## Numbers

Integers are written in decimal, with an optional leading `-`.

Frequencies, the base counter value and the ADC gain are written as
decimal numbers, with an optional leading `-`, an optional fractional
part, and an optional exponent, such as `360`, `360.0`, `0.5` or
`3.6e2`. Writers SHOULD write them in decimal notation, without an
exponent.

## Times and Dates

The base time has the form `H:M:S`, where `H` is hours (0 to 23), `M`
is minutes (0 to 59), and `S` is seconds (0 to 59), optionally with a
decimal part, such as `13:05:00` or `0:31:25.894`. Writers SHOULD
write two digits for hours, minutes and seconds, and at most three
decimal places for seconds. Readers SHOULD also accept the forms `M:S`
and `S`.

The base date has the form `D/M/Y`, where `D` is the day (1 to 31),
`M` is the month (1 to 12), and `Y` is the year, such as `25/4/1989`
or `25/04/1989`. Writers SHOULD write four digits for the year.

Writers SHOULD NOT write a base time or base date that is not known.
Readers SHOULD treat a date with a day, month or year of 0 as not
given.

## Examples

### MIT-BIH Arrhythmia Database, Record 100

```txt
100 2 360 650000 0:0:0 0/0/0
100.dat 212 200 11 1024 995 -22131 0 MLII
100.dat 212 200 11 1024 1011 20052 0 V5
# 69 M 1085 1629 x1
# Aldomet, Inderal
```

The record has 2 signals, sampled at 360 frames per second, and is
650000 frames long. Both signals are stored in one signal file,
`100.dat`, in format 212. Each has an ADC gain of 200 ADC units per
millivolt (the units are not given, so they are millivolts), an ADC
resolution of 11 bits and an ADC zero of 1024. The baseline is not
given, so it is equal to the ADC zero. The initial values are 995 and
1011, the checksums are -22131 and 20052, and the block sizes are 0.
The signal names are `MLII` and `V5`. The last two lines are info
strings.

The record line gives a base time of `0:0:0` and a base date of
`0/0/0`, which older writers used to mean that neither was recorded.
Readers treat the date as not given, but read the time as midnight. A
writer following this specification would leave both out.

### Signals in Separate Files

```txt
7001 2 250 525000
d0.7001 8 100 10 0 -53 -1279 0 ECG signal 0
d1.7001 8 100 10 0 -69 15626 0 ECG signal 1
```

This is record 7001 of the AHA Database. Each signal is stored in its
own file, in format 8 (first differences). The signal names contain
spaces. In the version of this example in the WFDB Application Guide,
the file names include directories, which this specification does not
allow.

### Multi-segment Record with a Fixed Layout

```txt
multi/3 2 360 45000
100s 21600
null 1800
100s 21600
```

The record `multi` has 3 segments and 2 signals, and is 45000 frames
long: the sum of its segment lengths. Segments 0 and 2 are the same
record, `100s`. Segment 1 is a record named `null`, supplied with WFDB
C, whose header file starts:

```txt
null 2 360 1800
* 0 0 0 0 0 0
* 0 0 0 0 0 0
```

Its signals are in format 0, so it has no signal files (the `*` file
names are not used), and its samples are invalid when read.

### Multi-segment Record with a Variable Layout

The header file `example-01.hea`:

```txt
example-01/4 2 125 3000 16:57:00.250 26/10/2023
example-01_layout 0
example-01_0001 1000
~ 500
example-01_0002 1500
```

Segment 0 has a length of 0, so it is the layout segment, and the
record has a variable layout. Segment 2 is a null segment. The record
starts at 250 milliseconds after 16:57 on 26 October 2023. The header
file of the layout segment, `example-01_layout.hea`:

```txt
example-01_layout 2 125 0
~ 0 100/mV 10 0 0 0 0 II
~ 0 1/mmHg 12 0 0 0 0 ABP
```

The signals of segments `example-01_0001` and `example-01_0002` are
matched to `II` and `ABP` by their names.
