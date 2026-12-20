# Adapters

An adapter is a small program that reads a test record with one WFDB
implementation, and prints what the implementation read, in the form
of [`expected.json`](../README.md#expected-values).
[`report.py`](../report.py) runs an adapter on every test case and
compares its output with the expected values.

| Directory                      | Implementation                                        |
| ------------------------------ | ----------------------------------------------------- |
| [`wfdb-c`](./wfdb-c)           | [WFDB C](https://github.com/bemoody/wfdb)             |
| [`wfdb-python`](./wfdb-python) | [WFDB Python](https://github.com/MIT-LCP/wfdb-python) |

## Interface

`report.py` runs an adapter in one of three ways:

```sh
ADAPTER record DIRECTORY RECORD
ADAPTER annotations DIRECTORY RECORD ANNOTATOR
ADAPTER write DIRECTORY < input.json
```

`DIRECTORY` is a copy of the test case, without `expected.json`.

The adapter prints a JSON object to standard output, with any of these
keys of `expected.json`: `header`, `signals`, `segments`, `comments`
and `samples` for a record, or `time_resolution`, `custom_types` and
`annotations` for an annotation file. Only the keys and fields that
the adapter gives are compared, so an adapter leaves out what the
implementation does not report. It should not leave out a value that
the implementation reports but gets wrong.

The adapter exits with:

- 0 if it read the record,
- 3 if the implementation does not support something the case needs,
  such as a signal format, with a message on standard error, or
- any other status if reading failed, with a message on standard
  error.

To write, the adapter reads a [write case](../README.md#write-cases)
from standard input, and writes the record or annotation file it
describes into `DIRECTORY` with the implementation. It prints nothing,
and exits with 0 if it wrote the files, 3 if the implementation cannot
write something the case needs, or any other status if the
implementation refused to write them or failed. It should pass the
values to the implementation as given, and not check them itself.

An adapter converts the implementation's results to the form of
`expected.json`, but should not correct them. Where an implementation
represents a value differently (for example, an uncalibrated ADC gain
as 0 rather than `null`), the adapter converts it, and its comments
say so.

## Adding an Implementation

1. Add a directory with the adapter, and a line to the table above.
2. Run it locally, from the root of the repository:

   ```sh
   python3 tests/report.py run --name NAME --version VERSION --url URL \
     --output tests/results/NAME.json -- ADAPTER...
   python3 tests/report.py render
   ```

3. Add a job for it to
   [`.github/workflows/implementations.yml`](../../.github/workflows/implementations.yml),
   and open a pull request with the adapter, the workflow and the
   results.

Implementations that cannot run in the workflow, such as those that
need a commercial license, can be added by committing a results file
made locally. The report shows the date of each set of results.
