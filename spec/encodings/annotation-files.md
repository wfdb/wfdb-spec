# Annotation Files

> This section is normative.

An annotation file holds the [annotations](../model/annotations.md) of
one annotator for one record. It is named
`<record name>.<annotator name>`, such as `100.atr`, and is in the
same directory as the record's header file.

This section describes the annotation file format that WFDB C calls
"MIT format". It is binary, and is read the same way on any computer.

## Words

An annotation file is a sequence of 16-bit **words**, each stored in 2
bytes, least significant byte first. Each word has two parts:

- **A**, bits 10 to 15: a code from 0 to 63.
- **I**, bits 0 to 9: a value from 0 to 1023.

The code A says what the word means:

| A        | Meaning                                                       |
| -------- | ------------------------------------------------------------- |
| 0        | End of file (if I is 0), or a null annotation (if I is not 0) |
| 1 to 49  | An annotation of [type](../model/annotations.md#type) A       |
| 50 to 58 | Reserved. Writers MUST NOT use these codes.                   |
| 59       | [SKIP](#skip)                                                 |
| 60       | [NUM](#num-chn-and-sub)                                       |
| 61       | [SUB](#num-chn-and-sub)                                       |
| 62       | [CHN](#num-chn-and-sub)                                       |
| 63       | [AUX](#aux)                                                   |

## Annotations

Each annotation is stored as:

1. Zero or more [SKIP](#skip) words, which move the time forward or
   back.
2. One **annotation word**, whose A is the annotation's type, and
   whose I is added to the time.
3. Zero or more [NUM, SUB, CHN and AUX](#num-chn-and-sub) words, which
   give the other fields of the annotation.

Readers keep a running time, which starts at 0. The time of an
annotation is the running time after its SKIP words and its I have
been added to it.

A word with A = 0 and I ≠ 0 is a **null annotation**, of type 0.
Writers use it where an annotation of type 0 is needed (see
[Definitions](#definitions)). Readers MAY ignore null annotations.

The file ends with a word of 0 (A = 0 and I = 0). Writers MUST write
it. Readers MUST NOT read beyond it.

### SKIP

A SKIP word has I = 0, and is followed by 4 bytes that hold a signed
32-bit integer: first its most significant 16 bits, then its least
significant 16 bits, each least significant byte first. Readers add
the integer to the running time.

Writers use a SKIP when the time from the previous annotation is more
than 1023, or is negative, and then write the annotation word with I
= 0. To write a null annotation, whose word must not be 0, writers use
a SKIP to the time before the annotation, and then a null annotation
word with I = 1.

### NUM, CHN and SUB

These words follow an annotation word, and set a field of that
annotation to I. The field is stored as the 10-bit I; readers use its
low 8 bits, as a signed integer for the subtype and number, and as an
unsigned integer for the channel.

| Word | Field                                      | When absent                                              |
| ---- | ------------------------------------------ | -------------------------------------------------------- |
| SUB  | [Subtype](../model/annotations.md#subtype) | 0                                                        |
| CHN  | [Channel](../model/annotations.md#channel) | The channel of the previous annotation (0 for the first) |
| NUM  | [Number](../model/annotations.md#number)   | The number of the previous annotation (0 for the first)  |

Writers SHOULD write a CHN or NUM word only when the field differs
from that of the previous annotation, and a SUB word only when the
subtype is not 0.

### AUX

An AUX word follows an annotation word, and gives its
[auxiliary information](../model/annotations.md#auxiliary-information).
I is the length of the information, from 1 to 255 bytes. The
information follows in the next I bytes. If I is odd, one more byte,
which writers MUST set to 0, follows to keep the file aligned to
words.

## Definitions

An annotation file MAY start with **definition annotations**: comment
annotations (type 22) at time 0, with a subtype of 0, whose auxiliary
information is text starting with `#` or a type number. Readers SHOULD
read them as described below, and SHOULD NOT present them as
annotations of the record.

- `## time resolution: F` gives the file's
  [time resolution](../model/annotations.md#time-resolution), F ticks
  per second, as a decimal number.
- `T M D` defines a
  [custom type](../model/annotations.md#custom-types), where T is the
  type number, M is its mnemonic, and D (optional) is its description,
  separated by spaces.
- `## annotation type definitions` and `## end of definitions` start
  and end a table of custom types. Writers SHOULD write `T M D`
  definitions inside such a table. Readers MUST apply a `T M D`
  definition whether or not it is inside a table, as WFDB C does.

Other definition annotations whose text starts with `#` MUST be
ignored by readers. The definitions end at the first annotation that
is not a definition annotation. Writers that write definitions SHOULD
end them with a null annotation at time 0.

### Example

An annotation file that sets a time resolution of 1000 ticks per
second, and defines type 42 as `X`, with the description "Arousal",
starts with comment annotations at time 0 with these auxiliary
information texts:

```txt
## time resolution: 1000
## annotation type definitions
42 X Arousal
## end of definitions
```

These are followed by a null annotation at time 0, and then the
annotations of the record.
