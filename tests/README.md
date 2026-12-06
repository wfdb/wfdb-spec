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

| Key           | Value                                                                             |
| ------------- | --------------------------------------------------------------------------------- |
| `description` | What the case tests.                                                              |
| `spec`        | Links to the sections of the specification that the case tests.                   |
| `record`      | The name of the record to read.                                                   |
| `header`      | The [record fields](../spec/model/records.md#record-fields).                      |
| `signals`     | The [signal fields](../spec/model/signals.md#signal-fields) of each signal.       |
| `segments`    | For a multi-segment record, the record name and length of each segment.           |
| `comments`    | The info strings of the header file.                                              |
| `samples`     | The samples of each signal, at the signal's own sampling frequency, from frame 0. |
| `annotator`   | For an annotation case, the annotator name of the annotation file to read.        |
| `annotations` | The annotations, other than definition annotations and null annotations.          |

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
  units and description of each signal. For a variable-layout record,
  these are the fields of the layout segment, and the samples have
  been converted to its ADC gains and baselines.
- An annotation case has `time_resolution`, in ticks per second, or
  `null` if the file does not give one, and `custom_types`, the types
  defined in the file. Annotation times are in ticks of the file's
  time resolution, or in frames if it gives none.
- A case without `samples` tests only the header file, and has no
  signal files.

## Cases

- **Header files:** the values of record and signal fields that are
  not given, signal lines that give only some fields, every record
  field, base times and dates, and the syntax of header files
  (carriage returns, tabs, empty lines, the version line, comment
  lines and info strings).
- **Signal files:** every format except the FLAC formats (508, 516 and
  524), with the largest and smallest values and invalid samples, and
  the ends of files in formats 212, 310 and 311. Also samples per
  frame, skew and byte offsets.
- **Multi-segment records:** fixed and variable layouts, including a
  null segment, a segment that lacks a signal, and conversion to the
  layout segment's ADC gains where samples fall exactly halfway
  between two integers.
- **Annotation files:** SKIP words forward and back, subtypes,
  channels and numbers, auxiliary information, a time resolution, and
  custom types.
