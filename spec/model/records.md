# Records

> This section is normative.

A WFDB record contains a continuous recording from a single subject. A
record is either:

- a **single-segment record**, with zero or more
  [signals](./signals.md), or
- a [**multi-segment record**](./multi-segment-records.md), made of
  one or more single-segment records that are read one after the
  other.

A record may have zero signals. For example, a record may be used only
to associate a set of annotation files.

## Record Names

Records are identified by record names of up to 50 characters. A
record name is case-sensitive, and must only contain letters, digits,
and underscores.

> **To do:** Published records also use hyphens in their names (for
> example, `p000878-2137-10-26-16-57` in the MIMIC-III Waveform
> Database Matched Subset). Decide whether to recognise this. See
> [#27](https://github.com/wfdb/wfdb-spec/issues/27).

## Files

There is no single 'record file'. A record is comprised of potentially
several files:

- One header file, named `<record_name>.hea`, which describes the
  record, its fields and its signals. See
  [Header Files](../encodings/header-files.md).
- Zero or more signal files, which hold the samples of the signals.
  The names of the signal files are given in the header file. The
  first part of each file name is not required to, but does
  conventionally match the record name, for example
  `<record_name>.dat` or `<record_name>_1.dat`. See
  [Signal Files](../encodings/signal-files.md).

A record may also have zero or more associated annotation files.
However, the header file does not have any structured fields which
specify associated annotation files, therefore the annotations are not
considered _part of_ the record. Annotation files are identified to be
associated with a record primarily by having the first parts of their
file names fully matching that of the record, for example
`<record_name>.qrs`. See [Annotations](./annotations.md).

## Record Fields

A record has the following fields. A field that is not given takes the
value shown in the second column.

| Field                        | Not given                       |
| ---------------------------- | ------------------------------- |
| Record name                  | (required)                      |
| Sampling frequency           | 250                             |
| Counter frequency            | Equal to the sampling frequency |
| Base counter value           | 0                               |
| Number of samples per signal | Unspecified                     |
| Base time                    | Undefined                       |
| Base date                    | Undefined                       |

The header syntax allows some fields to be given only when certain
other fields are given. Those rules are part of the syntax, and are
listed in [Header Files](../encodings/header-files.md#record-line).

### Sampling Frequency

The number of samples per second per signal. The sampling frequency
must be greater than zero.

### Counter Frequency

The number of counter ticks per second. The sampling and counter
frequencies are used to convert counter values into sample intervals.
Typically, the counter frequency may be derived from an analog tape
counter, or from page numbers in a chart recording.

### Base Counter Value

The counter value corresponding to sample 0.

### Number of Samples per Signal

Also known as the signal length, in samples. If it is zero or not
given, the number of samples is unspecified and checksum verification
of the signals is disabled. This usually occurs when the
record/signals are provided as an unbounded stream, or are still
undergoing writing. In all other cases, this value should be set.

### Base Time

The time of day that corresponds to the beginning of the record
(sample 0), using a 24-hour clock.

### Base Date

The date that corresponds to the beginning of the record (sample 0).

## Comments

A record may have comments: lines of free text. There is no common
standard for the content of comments. Records in one, or several data
sets may share similar conventions, but there are no guarantees, as
comments are optional. See
[Header Files](../encodings/header-files.md#comment-lines).

## Examples

Record names in the
[MIT DB](https://physionet.org/content/mitdb/1.0.0/#files) are
three-digit numbers. For instance, record `100` has a header file:
[`100.hea`](https://physionet.org/content/mitdb/1.0.0/100.hea). The
header specifies that the signal file `100.dat` contains the data of
its two signals.

The annotation files, `100.xws` and `100.atr` contain annotations of
the record.
