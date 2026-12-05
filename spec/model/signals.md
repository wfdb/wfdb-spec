# Signals

> This section is normative.

A signal (also called a channel) is a sequence of samples recorded
from one source, such as one ECG lead. The signals of a single-segment
record are numbered from 0, in the order in which they are given in
the header file.

Samples are stored in signal files (see
[Signal Files](../encodings/signal-files.md)). Several signals can
share the same signal file.

## Signal Fields

Each signal has the following fields. A field that is not given takes
the value shown in the second column.

| Field             | Not given                         |
| ----------------- | --------------------------------- |
| File name         | (required)                        |
| Format            | (required)                        |
| Samples per frame | 1                                 |
| Skew              | 0                                 |
| Byte offset       | 0                                 |
| ADC gain          | Uncalibrated (interpreted as 200) |
| Baseline          | Equal to the ADC zero             |
| Units             | Millivolts                        |
| ADC resolution    | 12 bits or 10 bits (see below)    |
| ADC zero          | 0                                 |
| Initial value     | Equal to the ADC zero             |
| Checksum          | Undefined                         |
| Block size        | 0                                 |
| Description       | Undefined                         |

The header syntax allows some fields to be given only when certain
other fields are given. Those rules are part of the syntax, and are
listed in [Header Files](../encodings/header-files.md#signal-lines).

### File Name

The name of the file in which samples of the signal are stored.
Several signals can share the same file. Signals contained in a given
file must be consecutive.

### Format

An integer that specifies the storage format of the signal. All
signals in a given file are stored in the same format. See
[Signal Files](../encodings/signal-files.md#signal-file-formats) for
the set of WFDB formats.

The samples per frame, skew and byte offset fields further describe
the encoding of samples within the signal file.

### Samples per Frame

Normally, all signals in a given record are sampled at the (base)
sampling frequency as specified for the record. In this case, the
number of samples per frame is 1 for all signals. If the signal was
sampled at some integer multiple, n, of the base sampling frequency,
however, each frame (set of samples) contains n samples of the signal,
and the number of samples per frame is n. Non-integer multiples of the
base sampling frequency are not supported. A common use for this field
is to enable associating signals with different sampling frequencies,
with the same record.

For example, to associate two signals with individual sampling
frequencies of 50 Hz and 100 Hz, set the sampling frequency of the
record to 50, and set the samples per frame of the second signal to 2.
Where two signals have an inconvenient lowest common multiple, such as
a signal with a sampling frequency of 100 Hz, and another with 101 Hz,
WFDB records currently do not offer a good way to associate them in
the same record.

### Skew

Ideally, within a given record, samples of different signals with the
same sample number are simultaneous (within one sampling interval). If
this is not the case (as, for example, when a multitrack analog tape
recording is digitized and the azimuth of the playback head does not
match that of the recording head), the skew between signals can
sometimes be determined (for example, by locating recorded waveform
features with known time relationships, such as calibration signals).
If this has been done, the skew field gives the (positive) number of
samples of the signal that are considered to precede sample 0. These
samples, if any, are included in the checksum.

### Byte Offset

Normally, signal files include only sample data. If a signal file
includes a preamble, however, this field specifies the offset in
bytes, from the beginning of the signal file, to sample 0 (i.e., the
length of the preamble). Data within the preamble is not included in
the signal checksum. The byte offset must be the same for all signals
within a given file (use the skew field to correct for intersignal
skew). This feature is provided only to simplify the task of reading
non-WFDB signal files.

### ADC Gain

The number of ADC units per physical unit: a floating-point number
that specifies the difference in sample values that would be observed
if a step of one physical unit occurred in the original analog signal.
For ECGs, the gain is usually roughly equal to the R-wave amplitude in
a lead that is roughly parallel to the mean cardiac electrical axis.

If the gain is not given, the signal amplitude is uncalibrated, and
the gain is interpreted to be 200.

### Baseline

An integer that specifies the sample value (in ADC units)
corresponding to 0 physical units. Note that the baseline need not be
a value within the ADC range; for example, if the ADC input range
corresponds to 200-300 degrees Kelvin, the baseline is the (extended
precision) value that would map to 0 degrees Kelvin.

### Units

A character string, without embedded whitespace or ASCII control
characters, that specifies the type of physical unit.

### ADC Resolution

The resolution, in bits, of the analog-to-digital converter used to
digitize the signal. Typical ADCs have resolutions between 8 and 16
bits.

If it is not given, it is interpreted to be 12 bits for
amplitude-format signals, or 10 bits for difference-format signals,
unless a lower value is specified by the format.

### ADC Zero

An integer that represents the amplitude (sample value) that would be
observed if the analog signal present at the ADC inputs had a level
that fell exactly in the middle of the input range of the ADC. For a
bipolar ADC, this value is usually zero, but a unipolar (offset
binary) ADC usually produces a non-zero value in the middle of its
range. Together with the ADC resolution, the ADC zero can be used to
determine the range of possible sample values.

### Initial Value

The value of the first sample in the signal. It is used only if the
signal is stored in a difference format.

### Checksum

A 16-bit signed checksum of all samples in the signal. (Thus the
checksum is independent of the storage format.) If the entire record
is read without skipping samples, and the record's number of samples
per signal is correct, the checksum is compared against a computed
checksum to verify that the signal file has not been corrupted.

### Block Size

An integer, usually zero. If the signal is stored in a file that must
be read in blocks of a specific size, however, this field specifies
the block size in bytes. (On UNIX systems, this is the case only for
character special files, corresponding to certain tape and raw disk
files. If necessary, the block size may be given as a negative number
to indicate that the associated file lacks I/O driver support for
fseek(3) operations.) All signals belonging to the same file have the
same block size.

### Description

Also known as the signal name, for example `MLII`. Any text, excluding
ASCII control characters, which describes the signal. Unlike the other
fields, the description may include embedded spaces.
