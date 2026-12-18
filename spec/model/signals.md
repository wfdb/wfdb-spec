# Signals

> This section is normative.

A **signal** is a sequence of integer samples from one source, such as
one ECG lead. The signals of a single-segment record are numbered from
0, in the order in which the header file lists them.

Samples are stored in [signal files](../encodings/signal-files.md).
Several signals can share one signal file. Signals that share a file
MUST be consecutive in the signal order, and MUST have the same
[format](#format), [byte offset](#byte-offset) and
[block size](#block-size).

## Signal Fields

| Field                                   | When not given        |
| --------------------------------------- | --------------------- |
| [File name](#file-name)                 | (required)            |
| [Format](#format)                       | (required)            |
| [Samples per frame](#samples-per-frame) | 1                     |
| [Skew](#skew)                           | 0                     |
| [Byte offset](#byte-offset)             | 0                     |
| [ADC gain](#adc-gain)                   | Uncalibrated          |
| [Baseline](#baseline)                   | Equal to the ADC zero |
| [Units](#units)                         | `mV` (millivolts)     |
| [ADC resolution](#adc-resolution)       | Unknown               |
| [ADC zero](#adc-zero)                   | 0                     |
| [Initial value](#initial-value)         | Equal to the ADC zero |
| [Checksum](#checksum)                   | Unknown               |
| [Block size](#block-size)               | 0                     |
| [Name](#name)                           | Unknown               |

The header syntax allows some fields to be given only when others are
given. These rules are part of the syntax (see
[Header Files](../encodings/header-files.md#signal-lines)).

### File Name

The name of the [signal file](../encodings/signal-files.md) that holds
the samples of the signal, in the same directory as the header file.
It SHOULD contain only ASCII letters, digits, underscores (`_`),
hyphens (`-`) and periods (`.`), and MUST NOT contain a directory
separator (`/` or `\`).

Signals in [format 0](../encodings/signal-files.md#format-0) have no
signal file. Their file name is not used.

### Format

The [signal file format](../encodings/signal-files.md#formats), given
by its number, such as `16` or `212`.

### Samples per Frame

The number of samples of the signal in each frame. It MUST be at
least 1.

The sampling frequency of the signal is its samples per frame
multiplied by the
[sampling frequency](./records.md#sampling-frequency) of the record.
This lets signals sampled at different frequencies share a record,
when each frequency is an integer multiple of the record's sampling
frequency. For example, a record with a sampling frequency of 125 can
hold a 125 Hz signal (1 sample per frame) and a 500 Hz signal (4
samples per frame).

### Skew

The number of samples of the signal, at its own sampling frequency,
that precede frame 0 in the signal file. It MUST NOT be negative.

Skew corrects for samples of different signals that should be
simultaneous but were not recorded at the same time, as when tracks of
an analog tape were read by a misaligned head. Readers start the
signal after the skewed samples, so that it lines up with the other
signals. Readers that align signals only to the nearest frame MAY
round the skew to a whole number of frames.

### Byte Offset

The number of bytes at the start of the signal file that come before
the first sample, such as a preamble written by other software. It
MUST NOT be negative. Readers ignore these bytes.

### ADC Gain

The number of ADC units per physical unit: the change in sample value
that a change of one physical unit in the original analog signal would
produce. It MUST NOT be zero.

A signal with no ADC gain is **uncalibrated**. Readers that need to
convert an uncalibrated signal to physical units SHOULD use a gain
of 200.

### Baseline

The sample value, in ADC units, that corresponds to zero physical
units. It is an integer, and need not be within the range of the ADC.

A sample value _v_ is converted to physical units as (_v_ − baseline)
/ ADC gain.

### Units

The physical units of the signal, such as `mV`, `mmHg` or `degC`. It
MUST NOT be empty, and MUST NOT contain whitespace or
[control characters](#name).

### ADC Resolution

The resolution, in bits, of the analog-to-digital converter that
digitized the signal. It MUST be at least 1. When it is not given, it
is unknown.

The ADC resolution describes the values the converter could produce,
which the format does not determine. Readers that need the range of
values a signal file can store, for example to check that samples can
be written in a format, SHOULD take it from the
[format](../encodings/signal-files.md), and not assume an ADC
resolution.

### ADC Zero

The sample value that the ADC would produce for an input exactly in
the middle of its range. It is an integer. For a bipolar ADC, it is
usually 0.

With an ADC resolution of _r_ bits, the ADC could produce sample
values from ADC zero − 2<sup>_r_ − 1</sup> to ADC zero + 2<sup>_r_ −
1</sup> − 1.

### Initial Value

The value of the first sample of the signal. It is an integer, and is
used only by [format 8](../encodings/signal-files.md#format-8), which
stores differences between samples.

### Checksum

A check on the samples of the signal: the sum of its first _n_ × _s_
samples in the signal file, where _n_ is the
[number of frames](./records.md#number-of-frames) and _s_ is the
[samples per frame](#samples-per-frame), taken modulo 2<sup>16</sup>,
as a signed 16-bit integer (−32768 to 32767). Samples are summed as
integers, as stored in the signal file (for format 8, as reconstructed
from the differences).
[Invalid samples](../encodings/signal-files.md#invalid-samples) are
summed as the value that represents them in the signal file.

The checksum does not depend on the [skew](#skew): it covers the
samples in the order of the file, so for a signal with a skew of _k_,
it includes the _k_ samples before frame 0, and not the last _k_
samples of the signal. This means that a skew can be added to a header
file without changing the checksum.

When the checksum is given, the
[number of frames](./records.md#number-of-frames) is known, and the
whole signal is read, readers SHOULD compare the checksum with the
samples read, and SHOULD report a mismatch.

### Block Size

For signal files that must be read in blocks of a fixed size, such as
some tape devices, the block size in bytes. Otherwise it is 0, and
writers SHOULD use 0.

### Name

The name of the signal, such as `MLII` or `ABP`. The WFDB Application
Guide calls it the signal description. It MUST NOT contain control
characters, and MUST NOT start or end with whitespace. Readers MUST
remove any whitespace at the start or end of a name, and treat an
empty name as no name.

Control characters are the characters in the Unicode general category
Cc: U+0000 to U+001F, and U+007F to U+009F. Whitespace is spaces and
tabs.
