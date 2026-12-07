# Records

> This section is normative.

A **record** is a continuous recording from a single subject. It is
described by one [header file](../encodings/header-files.md), and its
samples are stored in zero or more
[signal files](../encodings/signal-files.md).

A record is either:

- a **single-segment record**, which has zero or more
  [signals](./signals.md), or
- a [**multi-segment record**](./multi-segment-records.md), which is
  made of one or more single-segment records, read one after the
  other.

A record with zero signals is valid. It can be used, for example, to
give a sampling frequency and start time to a set of annotation files.

## Record Names

Every record has a **record name**, which identifies it. A record
name:

- MUST be 1 to 50 characters long,
- MUST contain only ASCII letters (`A`–`Z`, `a`–`z`), digits
  (`0`–`9`), underscores (`_`) and hyphens (`-`), and
- MUST NOT start with a hyphen.

Record names are case-sensitive.

Examples: `100`, `slp01a`, `p000878-2137-10-26-16-57`.

## Files of a Record

A record is made of these files, which are kept in the same directory:

- One header file, named `<record name>.hea`.
- The signal files named in the header file. Their names are commonly
  based on the record name (such as `<record name>.dat`), but this is
  not required.

A [multi-segment record](./multi-segment-records.md) has no signal
files of its own. Its header file lists its segments, each of which is
a single-segment record with its own header file and, usually, signal
files, in the same directory.

A record can also have [annotation files](./annotations.md). These are
associated with the record by name, and are not part of the record.

Instead of a directory, the files of a record, and its annotation
files, can be kept in a single
[record archive](../encodings/record-archives.md).

## Record Fields

| Field                                     | When not given                  |
| ----------------------------------------- | ------------------------------- |
| [Record name](#record-names)              | (required)                      |
| [Sampling frequency](#sampling-frequency) | 250                             |
| [Counter frequency](#counter-frequency)   | Equal to the sampling frequency |
| [Base counter value](#base-counter-value) | 0                               |
| [Number of frames](#number-of-frames)     | Unknown                         |
| [Base time](#base-time)                   | Unknown                         |
| [Base date](#base-date)                   | Unknown                         |

The header syntax allows some fields to be given only when others are
given. These rules are part of the syntax (see
[Header Files](../encodings/header-files.md#record-line)).

### Sampling Frequency

The number of frames per second. It MUST be greater than zero.

For a record whose signals all have one sample per frame, this is the
sampling frequency of every signal. See
[samples per frame](./signals.md#samples-per-frame) for records whose
signals are sampled at different frequencies.

### Counter Frequency

The frequency, in counts per second, of an external counter that ran
during the recording, such as the page numbers of a chart recording or
the counter of an analog tape. It MUST be greater than zero. Together
with the base counter value, it lets a counter value be converted into
a time in the record.

### Base Counter Value

The counter value at the start of the record (frame 0).

### Number of Frames

The length of the record, in frames. It is also called the number of
samples per signal, which is the same thing for a signal with one
sample per frame. It MUST NOT be negative.

When the number of frames is unknown, as when a record is being
written or is read from a stream, readers cannot verify
[checksums](./signals.md#checksum). Writers SHOULD give the number of
frames whenever it is known.

### Base Time

The time of day at the start of the record (frame 0), on a 24-hour
clock. It can be given to any precision.

### Base Date

The date of the start of the record (frame 0), in the Gregorian
calendar. The base date MUST NOT be given unless the base time is
given.

## Sample Times

Frame _n_ starts _n_ / _f_ seconds after frame 0, where _f_ is the
sampling frequency. The samples of a signal are evenly spaced: in a
signal with _s_ samples per frame, sample _j_ of frame _n_ (where _j_
is from 0 to _s_ − 1) is at (_n_ + _j_ / _s_) / _f_ seconds after
frame 0. Samples before frame 0, given by the
[skew](./signals.md#skew), are not part of the signal.

The [base time](#base-time) and [base date](#base-date) give the time
of day and the date of frame 0, so a sample at _t_ seconds after frame
0 was recorded _t_ seconds after the base time. A counter value _c_
corresponds to (_c_ − _b_) / _g_ seconds after frame 0, where _b_ is
the [base counter value](#base-counter-value) and _g_ is the
[counter frequency](#counter-frequency).

## Comments

A record can have **comments**: lines of free text, such as
information about the subject or the recording. Their content is not
defined by this specification, and readers SHOULD NOT rely on the
presence or format of particular information in them.

Comments are kept in the header file (see
[Comment Lines](../encodings/header-files.md#comment-lines)).
