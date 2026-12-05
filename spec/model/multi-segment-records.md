# Multi-segment Records

> This section is normative.

A multi-segment record is made of a sequence of one or more segments.
It has the same [record fields](./records.md#record-fields) as a
single-segment record, and its number of segments must be greater than
zero.

A segment is simply an ordinary (single-segment) record, with its own
header and signal files. By including segments in a multi-segment
record, the signals within them can be read as if they were continuous
signals, beginning with those in segment 0 and continuing with those
in segment 1, with no need for applications to do anything special to
move from one segment to another. The only restrictions are that
segments cannot themselves contain other segments (they must be
single-segment records), the sampling frequencies must not change from
segment to segment, and the number of samples per signal must be
defined for each segment.

A segment may appear more than once in a multi-segment record, and
storage formats may vary between segments.

## Segment Fields

Each segment has the following fields, both required:

- **Record name:** the name of the single-segment record that makes up
  the segment. It follows the same rules as other
  [record names](./records.md#record-names).
- **Number of samples per signal:** this must match the number of
  samples per signal of the single-segment record that makes up the
  segment.

The number of samples per signal of the multi-segment record must be
the sum of the lengths of its segments.

## Layouts

Two types of multi-segment records are defined.

1. In a **fixed-layout** record, the arrangement of signals is
   constant across all segments, and the signal gain, baseline, units,
   ADC resolution and zero, and description match for corresponding
   signals in all segments. Note, however, that it is not necessary to
   use the same signal storage format in all segments, and significant
   space savings may be possible in some cases by selecting an optimal
   format for each segment. Each segment of a fixed-layout record is
   an ordinary record containing one or more samples.
2. In a **variable-layout** record, the arrangement of signals may
   vary, signals may be absent in some segments, and the gains and
   baselines may change between segments. A variable-layout record can
   be identified by the presence of a layout segment, which must be
   segment 0 and must have a length of 0 samples. The layout segment
   has no associated signal files; its header file specifies the
   desired arrangement of signals and their gains and baselines.

## Null Segments

Variable-layout records may contain null segments. A null segment has
a length (its number of samples per signal), but no header or signal
files. When read, these samples have a NaN value.

> **To do:** WFDB samples are integers, so "NaN" is not precise (see
> [#8](https://github.com/wfdb/wfdb-spec/discussions/8)). Define how
> these samples are represented, together with invalid sample values
> in [Signal Files](../encodings/signal-files.md#missing-values).
