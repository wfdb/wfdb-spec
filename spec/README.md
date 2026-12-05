# WFDB Specification

> **Status:** Draft of version 1.0.0. Version 1.0.0 will describe the
> WFDB format as defined by the WFDB Software Package up to version
> 10.7, once it is fully documented here. See
> [#27](https://github.com/wfdb/wfdb-spec/issues/27) for the plan.

The WFDB specification describes how physiologic signals, and
annotations of them, are stored in files. It is in two parts:

- The **data model** describes records, signals and annotations: their
  fields, what the fields mean, and their values when not given.
- The **encodings** describe how the data model is written in files.

Sections marked "normative" are part of the specification. Sections
marked "informative" explain it, but do not add to it.

## Contents

Data model:

- [Records](./model/records.md)
- [Signals](./model/signals.md)
- [Multi-segment Records](./model/multi-segment-records.md)
- [Annotations](./model/annotations.md)

Encodings:

- [Header Files](./encodings/header-files.md)
- [Signal Files](./encodings/signal-files.md)
- [Annotation Files](./encodings/annotation-files.md)

Other:

- [Conformance](./conformance.md)
- [Format History](./appendices/format-history.md) (informative)

## Terminology

- **Record:** a continuous recording from a single subject, described
  by a header file.
- **Signal:** a sequence of samples from one source, also called a
  channel.
- **Sample:** a single integer value of a signal, in ADC units.
- **Frame:** the set of samples of all signals at one sample number. A
  signal may have more than one sample per frame.
- **Segment:** one of the single-segment records that make up a
  multi-segment record.
- **Annotation:** a label attached to a point in a record.

## Remaining Work for Version 1.0.0

Each page marks the work that remains with "To do". In summary:

- Annotations and annotation files.
- Signal formats 0, 508, 516 and 524, and invalid sample values.
- The `#wfdb` comment in header files.
- Hyphens in record names and fractional seconds in the base time,
  which published records use but the current rules do not allow.
- Requirements on readers and writers
  ([Conformance](./conformance.md)).
- Requirement key words (MUST, SHOULD, MAY), as defined in
  [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and
  [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174).
