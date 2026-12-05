# Format History

> This section is informative.

Before this specification, the WFDB format was defined by the WFDB
Software Package and its documentation, the
[WFDB Application Guide](https://physionet.org/physiotools/wag/) and
the [WFDB Programmer's Guide](https://physionet.org/physiotools/wpg/).
Changes to the format were tied to versions of the software.

Earlier drafts of the header file specification were called "WFDB
Header File version 10". They were based on the behavior of the WFDB
Software Package as of version 10.4.0, released on 2006-03-02. That
version extended the format of version 10.0.0, released on 2001-01-15,
in a backwards compatible manner, by adding new fields. A vast
majority of existing WFDB header files conform to that format. Prior
formats are considered obsolete.

## Changes by Software Version

The following changes to the header and signal file formats, and to
how the WFDB library interprets them, were collected in
[#8](https://github.com/wfdb/wfdb-spec/discussions/8). Most are fixes
of some sort, but since older software can read newer files
(incorrectly), they can also be regarded as changes to the format.

| Version | Change                                                       |
| ------- | ------------------------------------------------------------ |
| 10.0.1  | Format 311                                                   |
| 10.2.0  | Removed the limit of 32 signals per record                   |
| 10.2.0  | Removed the limit of 4 samples per frame                     |
| 10.4.0  | Variable-layout records                                      |
| 10.4.0  | The `#wfdb` comment                                          |
| 10.4.0  | The minimum sample value is treated as an invalid sample     |
| 10.5.0  | Formats 24 and 32                                            |
| 10.6.0  | Format 311 files without padding (3n+2 samples)              |
| 10.6.0  | Variable-layout records work with multiple frequencies       |
| 10.6.0  | Variable-layout sample scaling rounds instead of truncating  |
| 10.7.0  | Formats 508, 516 and 524                                     |
| 10.7.0  | Removed the limit of 254 characters per header line          |
| 10.7.0  | Multi-segment records work with byte offsets                 |
| 10.7.0  | Variable-layout records work with skews                      |
| 10.7.0  | Removed the limit of 2^31-1 samples on 32-bit systems        |
| 10.7.0  | Low-resolution sample averaging rounds instead of truncating |
