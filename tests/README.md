# Test Records

This directory holds small WFDB records, each paired with the values
that a reader conforming to the [specification](../spec/README.md)
should produce from it. They can be used to test WFDB software, and to
check that the specification says what it means to say.

The test records are informative. Where a test record and the
specification disagree, the specification is correct, and the test
record should be fixed.

## Layout

Each directory in [`records`](./records) is one test case. It holds
the files of one or more records, and an `expected.json` file.

The files are written by [`generate.py`](./generate.py), which encodes
them directly from the specification using only the Python standard
library. Do not edit them by hand: change `generate.py`, and run it
from the root of the repository:

```sh
python3 tests/generate.py
```

The checks on each pull request run
`python3 tests/generate.py --check`, which fails if the files are not
what `generate.py` writes.

## Expected Values

`expected.json` holds an object with these keys:

| Key           | Value                                                                                   |
| ------------- | --------------------------------------------------------------------------------------- |
| `description` | What the case tests.                                                                    |
| `spec`        | Links to the sections of the specification that the case tests.                         |
| `features`    | The [features](#features) that the case tests.                                          |
| `record`      | The name of the record to read.                                                         |
| `header`      | The [record fields](../spec/model/records.md#record-fields).                            |
| `signals`     | The [signal fields](../spec/model/signals.md#signal-fields) of each signal.             |
| `segments`    | For a multi-segment record, the record name and length of each segment.                 |
| `comments`    | The [info strings](../spec/encodings/header-files.md#comment-lines) of the header file. |
| `samples`     | The samples of each signal, at the signal's own sampling frequency, from frame 0.       |
| `annotator`   | For an annotation case, the annotator name of the annotation file to read.              |
| `annotations` | The annotations, other than definition annotations and null annotations.                |
| `error`       | For a damaged record that a reader should report, what is wrong with it.                |

A key that is left out is not tested by the case. For example, the
case for header syntax leaves out `comments`, since readers may return
comment lines that are not info strings, and some cases give only some
of the fields of each signal.

Values are given after applying the values of fields that are not
given, as listed in the data model. `null` means that a field is
unknown or not given, where the data model allows that (such as an
uncalibrated ADC gain), or that a sample is invalid.

Other details:

- Frequencies, the base counter value and ADC gains are numbers.
- The base time is a string of the form `HH:MM:SS.mmm`, and the base
  date a string of the form `YYYY-MM-DD`.
- Samples are in ADC units. Invalid samples are `null`, rather than
  the value that stores them in the signal file.
- For a multi-segment record, `signals` gives the ADC gain, baseline,
  units and name of each signal. For a variable-layout record, these
  are the fields of the layout segment, and the samples have been
  converted to its ADC gains and baselines, as WFDB C does (see
  [Variable Layout](../spec/model/multi-segment-records.md#variable-layout)).
- An annotation case has `time_resolution`, in ticks per second, or
  `null` if the file does not give one, and `custom_types`, the types
  defined in the file. Annotation times are in ticks of the file's
  time resolution, or in frames if it gives none.
- A case with `error` has no other values to compare. A reader passes
  it by reporting an error, rather than returning the record.
- A case without `samples` tests only the header file. It has no
  signal files, so a reader that cannot open a record without them
  should be given empty files.

## Features

Each case is labelled with the features of the specification that it
tests, listed in `FEATURES` in [`generate.py`](./generate.py). Most
cases test one feature, so that the
[implementation report](#implementations) can show which features an
implementation supports.

## Cases

- **Header files:** the values of record and signal fields that are
  not given, signal lines that give only some fields, every record
  field, base times and dates, info strings, signal names, and the
  syntax of header files (carriage returns, tabs, empty lines, the
  version line and comment lines).
- **Signal files:** every format, with the largest and smallest values
  and invalid samples, and the ends of files in formats 212, 310
  and 311. Also samples per frame, skew and byte offsets. The FLAC
  files (formats 508, 516 and 524) store samples without compression,
  so that `generate.py` can write them with the standard library, and
  have FLAC blocks that do not line up with WFDB frames.
- **Record length:** signal files that hold fewer frames than the
  record gives, in formats 16 and 212, or more, and records that do
  not give their number of frames, with one signal file or two of
  different lengths.
- **Multi-segment records:** fixed and variable layouts, including a
  null segment, a segment that lacks a signal, and conversion to the
  layout segment's ADC gains where samples fall exactly halfway
  between two integers.
- **Annotation files:** SKIP words forward and back, subtypes,
  channels and numbers, auxiliary information, a time resolution, and
  custom types.

## Implementations

[`IMPLEMENTATIONS.md`](../IMPLEMENTATIONS.md) shows which features
each WFDB implementation supports. It is written by
[`report.py`](./report.py) from the results of running each
implementation on the test records, using an
[adapter](./adapters/README.md) for each implementation. A scheduled
workflow updates it, and opens a pull request when the results change.
