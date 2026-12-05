# Changelog

Changes to the WFDB specification are listed here. Versions follow
[Semantic Versioning](https://semver.org), as described in
[#27](https://github.com/wfdb/wfdb-spec/issues/27).

## Unreleased

- Reorganised the specification into a data model (records, signals,
  multi-segment records and annotations) and encodings (header, signal
  and annotation files). The rules are unchanged.
- Marked the work that remains for version 1.0.0 with "To do" notes.
- Corrected two descriptions copied from the WFDB Application Guide:
  the second segment of the multi-segment header example is a record
  named "null" in format 0, not a null segment, and the samples of a
  null segment are invalid samples, not NaN.
