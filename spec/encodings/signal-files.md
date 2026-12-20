# Signal Files

> This section is normative.

A signal file holds the samples of one or more
[signals](../model/signals.md) of a record, in one of the
[formats](#formats) below. All signals in a file have the same format.
Signal files are binary, and are read the same way on any computer.

Signal files SHOULD have the extension `.dat`, such as `100.dat`, but
any [file name](../model/signals.md#file-name) is allowed.

## Layout

A signal file starts with the number of bytes given by the
[byte offset](../model/signals.md#byte-offset), which readers ignore.
The samples follow.

When a file holds more than one signal, their samples are interleaved,
frame by frame. For each frame, the file holds the samples of each of
its signals in signal order, and for each signal, as many consecutive
samples as its
[samples per frame](../model/signals.md#samples-per-frame).

For example, a file with three signals, each with one sample per
frame, holds the samples in this order, where _v_<sub>_f_,_s_</sub> is
the sample of signal _s_ in frame _f_:

_v_<sub>0,0</sub>, _v_<sub>0,1</sub>, _v_<sub>0,2</sub>,
_v_<sub>1,0</sub>, _v_<sub>1,1</sub>, _v_<sub>1,2</sub>, ...

If signal 1 instead had two samples per frame, the order would be:

_v_<sub>0,0</sub>, _v_<sub>0,1a</sub>, _v_<sub>0,1b</sub>,
_v_<sub>0,2</sub>, _v_<sub>1,0</sub>, _v_<sub>1,1a</sub>,
_v_<sub>1,1b</sub>, _v_<sub>1,2</sub>, ...

This order is the **sample stream** of the file. The
[formats](#formats) below say how the sample stream is stored as
bytes. Where a format packs several samples together, it packs
consecutive samples of the stream, which can belong to different
signals.

If a signal has a [skew](../model/signals.md#skew) of _k_, its first
_k_ samples in the file come before its frame 0. Readers discard them.

If the record's
[number of frames](../model/records.md#number-of-frames) is given, a
signal file MUST hold at least that many frames (plus any skewed
samples), and readers SHOULD report a signal file that holds fewer.
Such a reader MAY also return the frames before the end of the file.
Writers SHOULD NOT write data after the last frame, and readers MUST
ignore any data after it.

If the number of frames is not given, the record ends with the last
frame that every signal file holds in full.

## Invalid Samples

A sample can be **invalid**, meaning that its value is not known: for
example, if a sensor was disconnected. In every format except format
8, an invalid sample is stored as the smallest value that the format
can hold:

| Formats          | Invalid sample value |
| ---------------- | -------------------- |
| 80, 508          | −128                 |
| 310, 311         | −512                 |
| 212              | −2048                |
| 16, 61, 160, 516 | −32768               |
| 24, 524          | −8388608             |
| 32               | −2147483648          |

Readers MUST treat these values as invalid samples, and not as sample
values. Format 8 cannot store invalid samples, and every sample of a
format 0 signal is invalid.

## Formats

| Format | Description                                         | Bits per sample |
| ------ | --------------------------------------------------- | --------------- |
| 0      | [No signal file](#format-0)                         | —               |
| 8      | [8-bit first differences](#format-8)                | 8               |
| 16     | [16-bit, little-endian](#format-16)                 | 16              |
| 24     | [24-bit, little-endian](#format-24)                 | 24              |
| 32     | [32-bit, little-endian](#format-32)                 | 32              |
| 61     | [16-bit, big-endian](#format-61)                    | 16              |
| 80     | [8-bit offset binary](#format-80)                   | 8               |
| 160    | [16-bit offset binary](#format-160)                 | 16              |
| 212    | [12-bit, two samples in 3 bytes](#format-212)       | 12              |
| 310    | [10-bit, three samples in 4 bytes](#format-310)     | 10              |
| 311    | [10-bit, three samples in 4 bytes](#format-311)     | 10              |
| 508    | [8-bit, FLAC compressed](#formats-508-516-and-524)  | 8               |
| 516    | [16-bit, FLAC compressed](#formats-508-516-and-524) | 16              |
| 524    | [24-bit, FLAC compressed](#formats-508-516-and-524) | 24              |

Unless stated otherwise, samples are signed integers in two's
complement form.

### Format 0

A format 0 signal has no signal file, and every one of its samples is
[invalid](#invalid-samples). It is used for the signals of the layout
segment of a
[variable-layout record](../model/multi-segment-records.md#variable-layout),
and to describe a record whose samples are not available.

### Format 8

Each sample is stored as one byte: a signed 8-bit difference from the
previous sample of the same signal. Sample _n_ of a signal (counting
from 0) is its [initial value](../model/signals.md#initial-value) plus
its first _n_ + 1 differences. Writers SHOULD set the initial value to
the first sample, so that the first difference is 0.

A difference must be between −128 and 127. When the change between two
samples is larger, writers store the largest difference of the right
sign, and catch up over the following samples. Signals converted to
format 8 can therefore lose information.

### Format 16

Each sample is stored in 2 bytes, least significant byte first.

### Format 24

Each sample is stored in 3 bytes, least significant byte first.

### Format 32

Each sample is stored in 4 bytes, least significant byte first.

### Format 61

Each sample is stored in 2 bytes, most significant byte first.

### Format 80

Each sample is stored in 1 byte, in offset binary form: the byte, read
as an unsigned integer from 0 to 255, minus 128.

### Format 160

Each sample is stored in 2 bytes, least significant byte first, in
offset binary form: the 2 bytes, read as an unsigned integer from 0 to
65535, minus 32768.

### Format 212

Each pair of samples is stored in 3 bytes, _b_<sub>0</sub>,
_b_<sub>1</sub> and _b_<sub>2</sub>:

- The first sample is the 12-bit value whose bits 0 to 7 are
  _b_<sub>0</sub>, and whose bits 8 to 11 are bits 0 to 3 of
  _b_<sub>1</sub>.
- The second sample is the 12-bit value whose bits 0 to 7 are
  _b_<sub>2</sub>, and whose bits 8 to 11 are bits 4 to 7 of
  _b_<sub>1</sub>.

If the sample stream has an odd number of samples, the last sample is
stored in 2 bytes, as _b_<sub>0</sub> and _b_<sub>1</sub>, with bits 4
to 7 of _b_<sub>1</sub> set to 0.

### Format 310

Each group of three samples is stored in 4 bytes, as two 16-bit words,
each least significant byte first. Call them _w_<sub>0</sub> and
_w_<sub>1</sub>.

- The first sample is bits 1 to 10 of _w_<sub>0</sub>.
- The second sample is bits 1 to 10 of _w_<sub>1</sub>.
- The third sample is the 10-bit value whose bits 0 to 4 are bits 11
  to 15 of _w_<sub>0</sub>, and whose bits 5 to 9 are bits 11 to 15 of
  _w_<sub>1</sub>.

Bit 0 of each word is not used, and writers MUST set it to 0.

If the sample stream ends with one sample that does not complete a
group, it is stored as _w_<sub>0</sub> alone (2 bytes). If it ends
with two, they are stored as _w_<sub>0</sub> and _w_<sub>1</sub> (4
bytes), so that the file appears to end with an extra sample of 0.

### Format 311

Each group of three samples is stored in 4 bytes, as one 32-bit word,
least significant byte first:

- The first sample is bits 0 to 9.
- The second sample is bits 10 to 19.
- The third sample is bits 20 to 29.

Bits 30 and 31 are not used, and writers MUST set them to 0.

If the sample stream ends with one sample that does not complete a
group, it is stored in the first 2 bytes of a word. If it ends with
two, writers SHOULD store them in a full word (4 bytes), so that the
file appears to end with an extra sample of 0. Readers MUST also
accept two final samples stored in the first 3 bytes of a word.

### Formats 508, 516 and 524

The signal file is a stream in the
[FLAC (Free Lossless Audio Codec)](https://xiph.org/flac/format.html)
format, in which each signal of the file is one channel. The format
gives the number of bits per sample of the FLAC stream: 8 for format
508, 16 for format 516, and 24 for format 524.

- A file MUST hold at most 8 signals, since FLAC supports at most 8
  channels.
- All signals in the file MUST have the same samples per frame.
- Every sample MUST be within the range given by the bits per sample.
- Writers SHOULD set the FLAC sample rate to 96000, whatever the
  sampling frequency of the record. For compatibility with older FLAC
  decoders, they SHOULD NOT set it to 88200, 176400 or 192000.

FLAC blocks are not related to WFDB frames: a FLAC block can hold
several frames, and a frame can be split between FLAC blocks.
