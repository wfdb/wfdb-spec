# Changelog

Changes to the WFDB specification are listed here. Versions follow
[Semantic Versioning](https://semver.org), as described in
[GOVERNANCE.md](./GOVERNANCE.md#versions).

## 2.0.0 (YYYY-MM-DD)

This is a major version because readers that follow version 1.0.0,
including WFDB C 10.7, do not read JSON header files or record
archives.

- Added JSON header files, an encoding of the header file in JSON,
  with a JSON Schema. Readers must read header files in both
  encodings.
- Added record archives: a record, its segments and its annotation
  files in a single `.wfdb` file, which is a ZIP file with every file
  stored uncompressed. Readers must read records in archives.

## 1.0.0 (2026-12-23)

- Rewrote the specification from the WFDB Application Guide and the
  behaviour of WFDB C 10.7, in the structure of a data model (records,
  signals, multi-segment records and annotations) and encodings
  (header, signal and annotation files), with requirements stated
  using RFC 2119 key words.
- Added the annotation data model, the annotation file format, signal
  formats 0, 508, 516 and 524, invalid samples, the `#wfdb` version
  line, and conformance requirements for readers and writers.
- Added test records, with the values a reader should produce from
  each, including FLAC signal files.
- Added a report of the features each WFDB implementation supports,
  based on the test records.
- Corrected the checksum of a signal with a skew: it covers the first
  samples of the signal in the signal file, including those before
  frame 0, as in WFDB C.
- Added an appendix listing where the specification differs from the
  WFDB Application Guide.
- Clarified that the layout segment of a variable-layout record need
  not give its number of frames.
- Renamed the signal field that the WFDB Application Guide calls the
  description to the signal's name, since readers use it to identify
  signals. The header file encoding is unchanged.
- Defined which decimal numbers header files can give, allowed base
  times to any precision, and required writers not to write a date
  with a day, month or year of 0.
- Made the ADC resolution unknown when it is not given, instead of a
  value that depends on the format, since the format does not
  determine the resolution of the converter.
- Defined the time of each sample, required multi-segment records to
  give their number of frames, and required signal files to hold at
  least the number of frames, with any data after them ignored.
- Defined where a record ends when its number of frames is not given,
  allowed readers to return the frames before the end of a signal file
  that is too short, and added test records for signal files that are
  too short, too long, or have no number of frames.
- Did not allow whitespace at the start or end of signal names, and
  defined control characters. Required the signals of variable-layout
  records to be named, with unique names in the layout segment, and
  made the conversion of samples to the layout segment's ADC gains and
  baselines a description of WFDB C, until its meaning is defined.
- Required readers to apply custom type definitions that are not
  inside a table of definitions, as WFDB C does.
- Added write cases, which test that writers write records and
  annotation files that follow the specification, and refuse values
  that it does not allow, and a writing table to the implementation
  report.
