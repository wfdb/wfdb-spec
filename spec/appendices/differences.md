# Differences from the WFDB Application Guide

> This section is informative.

Before this specification, the WFDB format was described by the
[WFDB Application Guide](https://physionet.org/physiotools/wag/)
(pages
[header(5)](https://physionet.org/physiotools/wag/header-5.htm),
[signal(5)](https://physionet.org/physiotools/wag/signal-5.htm) and
[annot(5)](https://physionet.org/physiotools/wag/annot-5.htm)), and by
the behavior of WFDB C (formerly called the WFDB Software Package),
the C library and tools at <https://github.com/bemoody/wfdb>. This
specification is based on both. Where they differ from each other, or
from records in published databases, this specification makes a
choice, listed here.

## Records

- **Hyphens in record names.** The Application Guide allows letters,
  digits and underscores. Published databases also use hyphens (for
  example, the MIMIC-III Waveform Database Matched Subset, whose
  records have names such as `p000878-2137-10-26-16-57`), and WFDB C
  reads them. This specification allows hyphens, except as the first
  character, which command-line tools would read as an option.
- **Base time.** The Application Guide gives the form `HH:MM:SS`. WFDB
  C also reads fractional seconds, to a resolution of one millisecond,
  and the forms `MM:SS` and `SS`, and published records use them. This
  specification allows fractional seconds to any precision, and
  recommends that readers accept the shorter forms.
- **Base time not given.** The Application Guide says that software
  assumes midnight when the base time is not given. This specification
  treats it as unknown, so that readers do not report a start time
  that was never recorded.
- **Midnight.** Version 10.7.0 of WFDB C cannot open a record whose
  base time is midnight unless it also has a valid base date, so it
  rejects headers such as the Application Guide's example for record
  100, which gives `0:0:0 0/0/0`. Older writers used this to mean that
  neither was recorded. This specification reads such a base time as
  midnight, and the date as not given, and does not allow writers to
  write a date of 0.
- **Number of frames.** The Application Guide calls this field the
  "number of samples per signal". It counts frames, which differs from
  the number of samples of a signal with more than one sample per
  frame, so this specification names it accordingly.

## Signals

- **File names.** The Application Guide allows signal file names to
  include directories, and the name `-` for the standard input or
  output. These depend on the computer that reads the record, so this
  specification requires signal files to be in the same directory as
  the header file.
- **ADC resolution not given.** When a signal line does not give an
  ADC resolution, the Application Guide gives 12 bits for amplitude
  formats and 10 bits for difference formats, and WFDB C uses a value
  that depends on the format (for example, 8 bits for format 80). The
  ADC resolution describes the converter that digitized the signal,
  which the format does not determine, so this specification treats it
  as unknown.
- **ADC resolution of 0.** WFDB C keeps an ADC resolution of 0 written
  in a header file. Since 0 is not a valid resolution, this
  specification treats it as not given.
- **Format 0.** Up to version 10.3.16, WFDB C read the samples of
  format 0 signals as the ADC zero, and the `null` record supplied
  with it still describes them as zero. Since version 10.3.17, it
  reads them as invalid samples, and this specification follows it.
- **Format 8 reads that start after frame 0.** Each format 8 sample is
  the initial value plus every difference before it, so this
  specification defines the samples of a signal independently of where
  a reader starts. When WFDB C starts reading partway through a
  record, as `rdsamp -f` does, it skips the earlier differences
  without adding them, and its samples start from the initial value
  instead. Readers that start partway through a format 8 signal
  therefore need to add the differences that come before.
- **Invalid samples.** The Application Guide does not describe how
  invalid samples are stored. This specification follows WFDB C, which
  uses the smallest value of each format.
- **Name length.** The Application Guide limits the file name and
  signal description (here called the signal's name) together to 80
  characters. WFDB C does not enforce this, so this specification
  recommends it for compatibility, rather than requiring it.
- **Fixed-layout segments.** The Application Guide says that
  corresponding signals in the segments of a fixed-layout record
  match, but that WFDB C does not enforce it. This specification
  recommends it.
- **Signal names.** The Application Guide calls this field the signal
  description. This specification calls it the signal's name, since
  readers use it to identify signals. WFDB C keeps whitespace at the
  end of a name, and gives a signal with no name the name "record
  _name_, signal _n_". This specification does not allow whitespace at
  the start or end of a name, so that it cannot decide whether signals
  of a variable-layout record match. Readers remove it, and treat a
  signal with no name as having none.

## Header Files

- **Text encoding.** The Application Guide describes header files as
  ASCII. This specification allows UTF-8, and recommends ASCII.
- **Line length.** The Application Guide limits lines to 255
  characters. Version 10.7.0 of WFDB C removed the limit. This
  specification has no limit, and recommends 255 bytes for
  compatibility.
- **Version line.** The `#wfdb` version line, read since version
  10.4.0 of WFDB C, is not described in the Application Guide. This
  specification describes it.
- **Info strings.** The Application Guide describes info strings as
  the comment lines after the last signal line. WFDB C also returns
  comment lines between the record line and the signal lines, and
  comments from a separate file named `<record name>.info`. This
  specification follows the Application Guide, and does not include
  `.info` files.

## Annotation Files

- **AHA format.** The Application Guide describes a second annotation
  file format, used to exchange the AHA Database on tape. It is not
  part of this specification.
- **Definitions.** The Application Guide does not describe the
  definitions at the start of an annotation file: custom annotation
  types, and the time resolution (read since version 10.4.5 of WFDB
  C). This specification describes them.
- **Comment annotations at time 0.** WFDB C treats every comment
  annotation at time 0 with a subtype of 0 at the start of a file as a
  definition, and does not return it as an annotation, even if its
  text is not a definition. This specification treats only those whose
  text starts with `#` or a type number as definitions.
