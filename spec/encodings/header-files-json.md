# JSON Header Files

> This section is normative, except for the examples.

A header file can be written in JSON instead of the classic text
described in [Header Files](./header-files.md). Both encodings
describe the same [data model](../README.md#contents): every field
below is a field of a [record](../model/records.md),
[signal](../model/signals.md) or
[multi-segment record](../model/multi-segment-records.md), with the
meaning, requirements and values when not given that the data model
defines. Neither encoding can express anything that the other cannot,
so a header can be converted from one to the other and back without
changing the record (see [Conversion](#conversion)).

JSON headers name every field, so they can be read and validated with
standard tools. The [JSON Schema](https://json-schema.org/) in
[`header-2.0.schema.json`](../schemas/header-2.0.schema.json)
describes their structure.

## File Name and Detection

A JSON header file has the same name as a classic header file,
`<record name>.hea`, and records, segments and signal files are found
in the same way with either encoding.

To tell the encodings apart, a reader skips a UTF-8 byte order mark,
if present, and any spaces, tabs, carriage returns and line feeds at
the start of the file. If the next character is `{`, the file is a
JSON header. Otherwise it is a classic header, which can never start
with `{`.

Each header file uses one encoding. The segments of a multi-segment
record have their own header files, and each MAY use either encoding.

## General Rules

- A JSON header file is one JSON object, as defined by
  [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259), encoded in
  UTF-8. Writers MUST NOT write a byte order mark.
- Keys are case-sensitive, and MUST NOT be repeated within an object.
  The order of keys within an object has no meaning. The order of
  items within an array does: signals are numbered, and segments are
  read, in the order in which they appear.
- A field that is not given is left out. Keys MUST NOT have the value
  `null`. A field that is left out takes its value when not given, as
  listed in the data model.
- A header MUST match the schema. Some requirements, such as the
  agreement between a multi-segment record and its segments, cannot be
  checked by the schema, and are given only in the data model.

### Version

Every JSON header has a `wfdb_version` key: the version of this
specification that the header follows, as a string of the form
`"MAJOR.MINOR"`, such as `"2.0"`.

- A reader MUST refuse a header whose major version it does not
  support.
- A later minor version MAY add keys, but does not change the meaning
  of existing ones. A reader MUST ignore keys that it does not know in
  a header with a later minor version than it supports.
- A header MUST contain only the keys defined by the version it gives,
  and writers SHOULD give the lowest version that defines every key
  they write.

## Record

The header is an object with these keys:

| Key                  | Field                                                        | Type                   |
| -------------------- | ------------------------------------------------------------ | ---------------------- |
| `wfdb_version`       | [Version](#version)                                          | String (required)      |
| `record_name`        | [Record name](../model/records.md#record-names)              | String (required)      |
| `sampling_frequency` | [Sampling frequency](../model/records.md#sampling-frequency) | Number                 |
| `counter_frequency`  | [Counter frequency](../model/records.md#counter-frequency)   | Number                 |
| `base_counter_value` | [Base counter value](../model/records.md#base-counter-value) | Number                 |
| `number_of_frames`   | [Number of frames](../model/records.md#number-of-frames)     | Integer, at least 0    |
| `base_time`          | [Base time](../model/records.md#base-time)                   | [Time](#base-time)     |
| `base_date`          | [Base date](../model/records.md#base-date)                   | [Date](#base-date)     |
| `files`              | Signals, by [file](#files)                                   | Array                  |
| `number_of_signals`  | [Number of signals](../model/multi-segment-records.md)       | Integer, at least 0    |
| `segments`           | [Segments](#segments)                                        | Array, at least 1 item |
| `comments`           | [Comments](../model/records.md#comments)                     | Array of strings       |

A single-segment record has `files`, or neither `files` nor `segments`
if it has no signals. A multi-segment record has `segments`,
`number_of_signals` and `number_of_frames`, and no `files`.

Unlike the classic encoding, any field can be given without the
others. For example, a base time does not need a number of frames.

### Base Time

A string of the form `HH:MM:SS`, optionally followed by `.` and one or
more digits of fractional seconds, such as `"13:05:00"` or
`"16:57:00.250"`. Hours, minutes and seconds always have two digits.

### Base Date

A string of the form `YYYY-MM-DD`, such as `"1989-04-25"`.

### Comments

Each item of `comments` is one comment, without the leading `#`. A
comment MUST NOT contain a carriage return or line feed, since the
classic encoding writes each comment on one line.

## Files

The signals of a single-segment record are grouped by the signal file
that holds them. `files` is an array of objects with these keys:

| Key           | Field                                          | Type                              |
| ------------- | ---------------------------------------------- | --------------------------------- |
| `name`        | [File name](../model/signals.md#file-name)     | String                            |
| `format`      | [Format](../model/signals.md#format)           | Integer, at least 0 (required)    |
| `byte_offset` | [Byte offset](../model/signals.md#byte-offset) | Integer, at least 0               |
| `block_size`  | [Block size](../model/signals.md#block-size)   | Integer, at least 0               |
| `signals`     | The signals in the file, in order              | Array, at least 1 item (required) |

The format, byte offset and block size are given once for all the
signals in a file. The data model's requirement that signals sharing a
file are consecutive and agree on these fields therefore always holds.

`name` is required, and MUST NOT appear in more than one item of
`files`, except for signals in [format 0](./signal-files.md#format-0).
Those have no signal file, so an item with format 0 MUST NOT have a
`name`. A file name follows the rules of the data model, and MUST NOT
contain whitespace, which the classic encoding cannot write in a file
name.

Signals are numbered from 0 in the order in which they appear,
starting with the signals of the first item of `files`.

## Signals

Each item of `signals` is an object with these keys, all optional:

| Key                 | Field                                                      | Type                     |
| ------------------- | ---------------------------------------------------------- | ------------------------ |
| `name`              | [Name](../model/signals.md#name)                           | String                   |
| `samples_per_frame` | [Samples per frame](../model/signals.md#samples-per-frame) | Integer, at least 1      |
| `skew`              | [Skew](../model/signals.md#skew)                           | Integer, at least 0      |
| `adc_gain`          | [ADC gain](../model/signals.md#adc-gain)                   | Number, not 0            |
| `baseline`          | [Baseline](../model/signals.md#baseline)                   | Integer                  |
| `units`             | [Units](../model/signals.md#units)                         | String                   |
| `adc_resolution`    | [ADC resolution](../model/signals.md#adc-resolution)       | Integer, at least 1      |
| `adc_zero`          | [ADC zero](../model/signals.md#adc-zero)                   | Integer                  |
| `initial_value`     | [Initial value](../model/signals.md#initial-value)         | Integer                  |
| `checksum`          | [Checksum](../model/signals.md#checksum)                   | Integer, −32768 to 32767 |

A signal with no `adc_gain` is uncalibrated, and one with no
`adc_resolution` has an unknown ADC resolution. The classic encoding
writes these as 0.

`name` and `units` follow the rules of the data model: a name MUST NOT
contain control characters or start or end with whitespace, and units
MUST NOT be empty or contain whitespace or control characters.

## Segments

Each item of `segments` is an object with these keys:

| Key           | Field                                                           | Type                           |
| ------------- | --------------------------------------------------------------- | ------------------------------ |
| `record_name` | [Record name](../model/multi-segment-records.md#segment-fields) | String                         |
| `length`      | [Length](../model/multi-segment-records.md#segment-fields)      | Integer, at least 0 (required) |

A segment with no `record_name` is a
[null segment](../model/multi-segment-records.md#null-segments).

## Conversion

Converting a header between the encodings gives a header with the same
fields, each with the same value, except for the checksum described
below. A converter:

- keeps the order of signals and segments. Consecutive classic signal
  lines with the same file name become one item of `files`, and each
  signal in an item of `files` becomes one classic signal line, with
  the item's format, byte offset and block size;
- leaves out, when converting to JSON, the fields that the classic
  encoding writes as a placeholder for a field that is not given: an
  ADC gain, ADC resolution or number of frames of 0, a checksum of 0
  in a record whose number of frames is not given, and the file name
  of a format 0 signal;
- writes, when converting to classic, the placeholder or the value
  when not given for each field that the classic encoding cannot leave
  out because a later field is given, and `~` as the file name of a
  format 0 signal and the record name of a null segment. The classic
  encoding has no placeholder for a checksum that is not given in a
  record whose number of frames is given, since a checksum of 0 is
  then a value. If such a signal has a later field, such as a
  description, a converter writes the checksum of the signal's samples
  if it can read the signal file, and 0 otherwise;
- writes times and dates in the form each encoding uses, such as the
  classic time `13:5:0` as `"13:05:00"`, and the classic date
  `25/4/1989` as `"1989-04-25"`;
- keeps the comments in order. When converting to classic, it writes
  them as [info strings](./header-files.md#comment-lines), each `#`
  followed directly by the comment. The position of classic comment
  lines among the other lines is not kept;
- leaves out the classic
  [version line](./header-files.md#version-line), which gives the
  version of WFDB C needed to read a classic header.

A converter MAY leave out any field whose value is the value when not
given, or write it.

## Examples

These are the examples of [Header Files](./header-files.md#examples),
in JSON.

### Long-Term ST Database, Record s20011

The first lines of the header file, with its first info string:

```json
{
  "wfdb_version": "2.0",
  "record_name": "s20011",
  "sampling_frequency": 250,
  "number_of_frames": 20594750,
  "base_time": "17:08:00",
  "base_date": "1994-12-09",
  "files": [
    {
      "name": "s20011.dat",
      "format": 212,
      "signals": [
        {
          "name": "ML2",
          "adc_gain": 200,
          "units": "mV",
          "adc_resolution": 12,
          "initial_value": 55,
          "checksum": -18395
        },
        {
          "name": "MV2",
          "adc_gain": 200,
          "units": "mV",
          "adc_resolution": 12,
          "initial_value": 81,
          "checksum": 5078
        }
      ]
    }
  ],
  "comments": ["Age: 58  Sex: M"]
}
```

The classic header gives an ADC zero of 0 and a block size of 0, which
are the values when not given, so they are left out. The baseline is
not given in either encoding, so it is equal to the ADC zero.

### Signals in Separate Files

```json
{
  "wfdb_version": "2.0",
  "record_name": "7001",
  "sampling_frequency": 250,
  "number_of_frames": 525000,
  "files": [
    {
      "name": "d0.7001",
      "format": 8,
      "signals": [
        {
          "name": "ECG signal 0",
          "adc_gain": 100,
          "adc_resolution": 10,
          "initial_value": -53,
          "checksum": -1279
        }
      ]
    },
    {
      "name": "d1.7001",
      "format": 8,
      "signals": [
        {
          "name": "ECG signal 1",
          "adc_gain": 100,
          "adc_resolution": 10,
          "initial_value": -69,
          "checksum": 15626
        }
      ]
    }
  ]
}
```

### Multi-segment Record with a Fixed Layout

```json
{
  "wfdb_version": "2.0",
  "record_name": "multi",
  "sampling_frequency": 360,
  "number_of_frames": 45000,
  "number_of_signals": 2,
  "segments": [
    { "record_name": "100s", "length": 21600 },
    { "record_name": "null", "length": 1800 },
    { "record_name": "100s", "length": 21600 }
  ]
}
```

The header of the segment `null`, whose signals are in format 0 and
have no file name:

```json
{
  "wfdb_version": "2.0",
  "record_name": "null",
  "sampling_frequency": 360,
  "number_of_frames": 1800,
  "files": [
    { "format": 0, "signals": [{ "checksum": 0 }, { "checksum": 0 }] }
  ]
}
```

The classic header writes the ADC gain and ADC resolution of these
signals as 0, so they are uncalibrated and their ADC resolution is
unknown. Its number of frames is given, so its checksums of 0 are
values, not placeholders.

### Multi-segment Record with a Variable Layout

```json
{
  "wfdb_version": "2.0",
  "record_name": "example-01",
  "sampling_frequency": 125,
  "number_of_frames": 3000,
  "base_time": "16:57:00.250",
  "base_date": "2023-10-26",
  "number_of_signals": 2,
  "segments": [
    { "record_name": "example-01_layout", "length": 0 },
    { "record_name": "example-01_0001", "length": 1000 },
    { "length": 500 },
    { "record_name": "example-01_0002", "length": 1500 }
  ]
}
```

The layout segment, `example-01_layout.hea`:

```json
{
  "wfdb_version": "2.0",
  "record_name": "example-01_layout",
  "sampling_frequency": 125,
  "files": [
    {
      "format": 0,
      "signals": [
        {
          "name": "II",
          "adc_gain": 100,
          "units": "mV",
          "adc_resolution": 10
        },
        {
          "name": "ABP",
          "adc_gain": 1,
          "units": "mmHg",
          "adc_resolution": 12
        }
      ]
    }
  ]
}
```

The classic layout header gives a number of frames of 0, which means
that it is not given, so it is left out, and so are its checksums of
0, which are placeholders for the same reason.
