# Multi-segment Records

> This section is normative.

A **multi-segment record** is a sequence of one or more **segments**.
Each segment is a single-segment record, with its own header and
signal files in the same directory as the multi-segment record's
header file. Readers present the signals of a multi-segment record as
continuous signals: the frames of segment 0, followed by those of
segment 1, and so on.

Segments make it possible to split a long recording into several
files, to change signal formats or arrangements during a recording,
and to reuse a record in several places (a segment can appear more
than once).

The fields of a single-segment record apply to all of its samples. A
recording that is kept as one record therefore needs a new segment
whenever its signals change: when a signal starts or stops, or when a
signal's fields, such as its ADC gain or baseline, change. If the set
of signals or their order changes, the record needs a
[variable layout](#variable-layout). A variable layout is also the way
to record a change of ADC gain or baseline, since corresponding
signals in the segments of a [fixed layout](#fixed-layout) are
expected to have the same ones.

A multi-segment record has the same
[record fields](./records.md#record-fields) as a single-segment
record, and also:

- a **number of signals**, which MUST equal the number of signals in
  each segment of a fixed-layout record, or in the layout segment of a
  variable-layout record, and
- a list of one or more **segments**, each with the fields below.

A multi-segment record MUST give its
[number of frames](./records.md#number-of-frames), which MUST be the
sum of the lengths of its segments.

## Segment Fields

| Field       | Meaning                                                       |
| ----------- | ------------------------------------------------------------- |
| Record name | The name of the segment's record, or none for a null segment. |
| Length      | The number of frames in the segment.                          |

The record of each segment:

- MUST be a single-segment record,
- MUST have the same sampling frequency as the multi-segment record,
  and
- MUST give its number of frames, which MUST equal the length of the
  segment, except for the [layout segment](#variable-layout) of a
  variable-layout record.

The layout segment has a length of 0 and no samples, and its number of
frames need not be given. Header files of layout segments give a
number of frames of 0, which the
[record line](../encodings/header-files.md#record-line) treats as not
given.

## Layouts

A multi-segment record has one of two layouts.

### Fixed Layout

Every segment has the same signals, in the same order. Corresponding
signals in different segments SHOULD have the same ADC gain, baseline,
units, ADC resolution, ADC zero and name. Their formats MAY differ, so
that each segment can use the most compact format for its samples.

Every segment of a fixed-layout record MUST have a length of 1 or
more.

### Variable Layout

Segments can have different signals, in different orders, and with
different gains and baselines. A record has a variable layout when its
first segment (segment 0) has a length of 0. That segment is the
**layout segment**.

The layout segment's header file lists the signals of the
multi-segment record, in order, with their ADC gains, baselines and
other fields. It has no signal files: its signals use
[format 0](../encodings/signal-files.md#format-0).

Signals are matched by their [name](./signals.md#name):

- Every signal of the layout segment MUST have a name, and the names
  in the layout segment MUST be unique.
- Every signal of the other segments MUST have a name that is in the
  layout segment, and names SHOULD be unique within each segment.

When reading a variable-layout record, readers match the signals of
each segment to the signals of the layout segment by their names, and
return [invalid samples](../encodings/signal-files.md#invalid-samples)
for any signal of the layout segment that a segment does not have.

Segments other than the layout segment MUST have a length of 1 or
more.

The meaning of the ADC gains and baselines of the layout segment is
not yet defined (see
[#47](https://github.com/wfdb/wfdb-spec/issues/47)). WFDB C converts
the samples of each signal to the ADC gain and baseline given in the
layout segment, rounding to the nearest integer, with values exactly
halfway between two integers rounded up (towards positive infinity).

### Null Segments

A variable-layout record can contain **null segments**: segments with
a length but no record. A null segment has no header or signal files.
When read, every sample of a null segment is invalid.
