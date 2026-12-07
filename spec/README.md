# WFDB Specification

> **Status:** Draft of version 1.0.0, open for discussion. Version
> 1.0.0 describes the WFDB format as written by the WFDB Software
> Package up to version 10.7, and as found in published databases.
> Nothing in this draft is final. Where it departs from the WFDB
> Application Guide, the reasons are listed in
> [Differences from the WFDB Application Guide](./appendices/differences.md),
> and comments on those choices are especially welcome. See
> [#27](https://github.com/wfdb/wfdb-spec/issues/27) for how the
> specification is managed.

The WFDB specification describes how physiologic signals, and
annotations of them, are stored in files. It has two main parts:

- The **data model** describes what a record contains: its signals,
  segments and annotations, the fields of each, what the fields mean,
  and their values when not given.
- The **encodings** describe how the data model is written in files:
  header files, signal files and annotation files.

The [conformance](./conformance.md) section collects the requirements
on software that reads and writes WFDB files.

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
- [Record Archives](./encodings/record-archives.md)

Other:

- [Conformance](./conformance.md)
- [Differences from the WFDB Application Guide](./appendices/differences.md)
  (informative)
- [Format History](./appendices/format-history.md) (informative)

## Conventions

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and
"OPTIONAL" in this specification are to be interpreted as described in
BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and
[RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only
when, they appear in all capitals, as shown here.

Each section is marked as normative or informative. Normative sections
are part of the specification. Informative sections, examples and
notes explain it, but do not add requirements.

Numbers written as `0x...` are hexadecimal. Bits are numbered from 0,
the least significant bit.

## Terminology

- **Record:** a continuous recording from a single subject, described
  by a header file.
- **Signal:** a sequence of samples from one source, such as one ECG
  lead. Also called a channel.
- **Sample:** one integer value of a signal, in ADC units.
- **Frame:** the samples of all signals of a record that belong to one
  sampling interval of the record. A signal contributes one or more
  samples to each frame (see
  [samples per frame](./model/signals.md#samples-per-frame)).
- **Sampling frequency:** the number of frames per second.
- **Signal file:** a file that holds the samples of one or more
  signals.
- **Segment:** one of the single-segment records that make up a
  multi-segment record.
- **Annotation:** a label attached to a point in time in a record.
- **Reader** and **writer:** software that reads or writes WFDB files.
