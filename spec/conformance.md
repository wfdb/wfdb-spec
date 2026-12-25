# Conformance

> This section is normative.

This section says what it means for files and software to conform to
this specification. The requirements themselves are given in the other
sections; this section collects the most important ones.

## Files

A record conforms to this specification if its header file, signal
files and annotation files meet every requirement (MUST and MUST NOT)
of the [data model](./README.md#contents) and the
[encodings](./README.md#contents).

## Readers

A conforming reader:

- MUST read every conforming record correctly, for the parts of the
  specification that it supports. For example, a reader that does not
  support FLAC formats MUST report that it cannot read a format 516
  signal, rather than return incorrect samples.
- MUST read header files in both encodings: the
  [classic encoding](./encodings/header-files.md) and
  [JSON](./encodings/header-files-json.md).
- MUST read records in
  [record archives](./encodings/record-archives.md).
- MUST apply the values of fields that are not given, as listed in the
  [data model](./README.md#contents).
- MUST treat the
  [invalid sample values](./encodings/signal-files.md#invalid-samples)
  of each format as invalid samples.
- MUST ignore lines of a header file beyond the signal or segment
  lines that the record line calls for, other than comment lines.
- SHOULD verify [checksums](./model/signals.md#checksum) when it reads
  a whole signal, and SHOULD report a mismatch.
- SHOULD accept the forms of header files that older writers produced,
  where this specification says so, such as base times without hours.

## Writers

A conforming writer:

- MUST write conforming records and annotation files.
- MAY write header files in either encoding. Readers that follow
  earlier versions of this specification, including WFDB C 10.7, read
  only the classic encoding, so writers SHOULD write classic header
  files unless JSON is requested.
- MAY write a record in a
  [record archive](./encodings/record-archives.md). Readers that
  follow earlier versions of this specification, including WFDB C
  10.7, do not read archives, so writers SHOULD write the files of a
  record in a directory unless an archive is requested.
- MUST end every annotation file with an
  [end of file word](./encodings/annotation-files.md#annotations).
- SHOULD follow every recommendation (SHOULD) of the encodings, so
  that older readers can read its files. In particular, it SHOULD use
  only ASCII characters in header files, keep header lines to at most
  255 bytes, and write the comments of a record as
  [info strings](./encodings/header-files.md#comment-lines).
- SHOULD give the
  [number of frames](./model/records.md#number-of-frames) and the
  [checksum](./model/signals.md#checksum) of every signal when they
  are known.
