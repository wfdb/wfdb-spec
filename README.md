# Waveform Database Specifications

This repository is used to document specifications for Waveform
Database (WFDB) files and concepts. See the [spec](./spec) directory
for the formal documentation.

Go to <https://wfdb.io> for an overview of WFDB, along with a list of
available WFDB packages, such as WFDB C and WFDB Python.

## WFDB File Specifications

The specification details a set of
[signal](./spec/encodings/signal-files.md) and
[annotation](./spec/encodings/annotation-files.md) file formats, known
as "WFDB format."

These file formats were invented along with, and used by, the original
WFDB package, WFDB C (formerly called the WFDB Software Package).
Traditionally, WFDB C and the specifications were inextricably linked,
which has led to ambiguity about what "WFDB format" actually means.
Historically, these file formats have also been referred to as "MIT
format." This term should NOT be further used.

There are also other file formats that WFDB C supports reading,
including [EDF](https://www.edfplus.info/) and AHA. These file formats
are NOT part of the WFDB specification, despite being frequently
referred to as "WFDB compatible." This term should also NOT be further
used.

This specification is the reference for the WFDB format. WFDB C, WFDB
Python and other software implement it, and where they differ from it,
the specification decides. It replaces the descriptions of the format
in the WFDB [Programmer's](https://physionet.org/physiotools/wpg/) and
[Application](https://physionet.org/physiotools/wag/wag.htm) guides.
Where it differs from them, the reasons are listed in
[Differences from the WFDB Application Guide](./spec/appendices/differences.md).

The specification has its own version number. Changes are listed in
[CHANGELOG.md](./CHANGELOG.md), and [GOVERNANCE.md](./GOVERNANCE.md)
describes how it is maintained, changed and released.

## Test Records

The [tests](./tests) directory holds small WFDB records, with the
values a reader should produce from each, for testing WFDB software.
[IMPLEMENTATIONS.md](./IMPLEMENTATIONS.md) shows which features of the
specification each WFDB implementation supports, based on these
records.

## Citing the Specification

To cite the specification, use its DOI,
[10.5281/zenodo.25547459](https://doi.org/10.5281/zenodo.25547459),
which always resolves to the latest version. Each version also has its
own DOI, listed on [Zenodo](https://doi.org/10.5281/zenodo.25547459):
version 2.0.0 is
[10.5281/zenodo.25670386](https://doi.org/10.5281/zenodo.25670386), and
version 1.0.0 is
[10.5281/zenodo.25547460](https://doi.org/10.5281/zenodo.25547460).
[CITATION.cff](./CITATION.cff) gives the authors and other details.

## Discussions and Issues

We strongly encourage WFDB users to participate in the
[discussions](https://github.com/wfdb/wfdb-spec/discussions). Please
use the discussions section for:

- Discussing new ideas and feature requests
- General questions and comments

Examples:

- "WFDB is very difficult to understand as a beginner"
- "Exploration of a new WFDB annotation file format"
- "Exploration of a new WFDB record format"
- "Should I worry about the endianness of my machine when choosing a
  file format?"

Please use [issues](https://github.com/wfdb/wfdb-spec/issues) for:

- Identifying and tracking bugs in this repository
- Tracking specific tasks and accepted feature requests

Examples:

- "Typo in X README file"
- "Ambiguous description of file format X"
- "Adding description of FLAC format dat file"

We aim to keep issues clean in order to facilitate better task
tracking. Please raise issues/discussions about specific
implementation packages in their respective repositories rather than
here.

To propose a change to the specification, see
[CONTRIBUTING.md](./CONTRIBUTING.md).
