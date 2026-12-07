# Record Archives

> This section is normative, except for the notes and the example.

A **record archive** holds all the files of one
[record](../model/records.md) in a single file, so that the record can
be stored, copied and shared as one file. The files inside it are the
same files, byte for byte, as when the record is kept in a directory,
so every other section of this specification applies to them
unchanged. An archive is in effect the record's directory.

## Format

A record archive is a ZIP file, as described in the
[ZIP File Format Specification](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT),
named `<record name>.wfdb`.

Writers:

- MUST store every file uncompressed (compression method 0, "stored"),
- MUST NOT encrypt files, and
- MAY use the ZIP64 extensions, and MUST use them for an archive or a
  file that is too large for the original ZIP format.

Readers MUST read files that are stored uncompressed, and MUST support
the ZIP64 extensions. Readers MAY read files that are compressed, and
MUST report that they cannot read a file that is compressed or
encrypted in a way that they do not support, rather than return
incorrect samples.

> **Note:** Because files are stored uncompressed, each file's bytes
> are at a known position in the archive, which the archive's central
> directory gives. A reader can read part of a signal file, such as a
> range of frames, by reading only those bytes, without reading or
> decompressing the rest of the archive. This also works for an
> archive on a web server that supports HTTP range requests: a reader
> can fetch the central directory at the end of the archive, then only
> the bytes it needs.

## Contents

An archive holds one record. It contains:

- the record's [header file](./header-files.md), named
  `<record name>.hea`, where the record name is the archive's name
  without `.wfdb`,
- the [signal files](./signal-files.md) that the header file names,
  and
- for a [multi-segment record](../model/multi-segment-records.md), the
  header and signal files of each of its segments, including the
  layout segment of a variable-layout record.

An archive MAY also contain [annotation files](./annotation-files.md)
of the record, and other files. Readers MUST ignore files that they do
not use.

Every file is at the top level of the archive: its name in the archive
is its file name, with no directory. Writers MUST NOT write a file
name more than once, or write directories. Readers MUST ignore files
in directories, such as those that some operating systems add when
they create a ZIP file.

The files of a record, and of its segments, MUST all be in the same
archive. A header file in an archive cannot refer to files outside it.

## Finding a Record

A record in an archive is identified by the archive. Readers that
accept the path of a record SHOULD accept the path of an archive, such
as `data/100.wfdb`, and read the record named after it.

Readers that look up a record by its name, such as `100` in the
directories of a search path, MAY also look for an archive named
`<record name>.wfdb`. If a directory contains both the header file
`<record name>.hea` and the archive `<record name>.wfdb`, readers MUST
read the header file, and the record's files outside the archive.

## Example

The archive `100.wfdb` of record 100 of the MIT-BIH Arrhythmia
Database, with its reference beat annotations:

```txt
100.hea
100.dat
100.atr
```

Its header file is the one in the
[Header Files example](./header-files.md#mit-bih-arrhythmia-database-record-100),
and names the signal file `100.dat`. Reading the record from the
archive gives the same samples and annotations as reading it from the
three files in a directory.
