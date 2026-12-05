# Annotations

> This section is normative.

An **annotation** is a label attached to a point in time in a record,
such as the location and type of a heartbeat, or the start of a
rhythm.

Annotations are stored in
[annotation files](../encodings/annotation-files.md). A record can
have any number of annotation files, each written by one **annotator**
(a person or a program). An annotation file is associated with a
record by its name, `<record name>.<annotator name>`, such as
`100.atr`. An annotator name SHOULD contain only ASCII letters, digits
and underscores.

Annotation files are not part of the record: they can be added or
removed without changing the record's header or signal files.

## Annotation Fields

| Field                                           | When not given |
| ----------------------------------------------- | -------------- |
| [Time](#time)                                   | (required)     |
| [Type](#type)                                   | (required)     |
| [Subtype](#subtype)                             | 0              |
| [Channel](#channel)                             | 0              |
| [Number](#number)                               | 0              |
| [Auxiliary information](#auxiliary-information) | None           |

### Time

The time of the annotation, as a number of ticks from the start of the
record. By default, there is one tick per frame (see
[sampling frequency](./records.md#sampling-frequency)). An annotation
file MAY give a different [time resolution](#time-resolution).

### Type

The kind of annotation, as an integer from 1 to 49. The
[standard annotation types](#standard-annotation-types) are listed
below. An annotation file MAY [define other types](#custom-types).

### Subtype

An integer from −128 to 127 that refines the type. Its meaning depends
on the type and on the annotator.

### Channel

An integer from 0 to 255. Annotators commonly use it for the number of
the signal that the annotation refers to.

### Number

An integer from −128 to 127. Its meaning depends on the annotator.

### Auxiliary Information

Up to 255 bytes of data attached to the annotation. For most types, it
is text. For example, rhythm annotations (type 28) give the new
rhythm, such as `(AFIB`, and comment annotations (type 22) give the
comment.

## Time Resolution

An annotation file MAY give its own time resolution, in ticks per
second. The times of its annotations are then counted in those ticks,
rather than in frames. This lets annotations be placed more precisely
than one frame.

## Custom Types

An annotation file MAY define the mnemonic and description of
annotation types, which then apply to that file. Writers SHOULD use
this only for types that are not
[standard](#standard-annotation-types).

## Order

Annotations in a file SHOULD be in order of time. Annotations at the
same time SHOULD be in order of channel, then number.

## Standard Annotation Types

Each type has a short mnemonic, which software uses to display it.

| Type | Mnemonic | Meaning                                                    |
| ---- | -------- | ---------------------------------------------------------- |
| 1    | `N`      | Normal beat                                                |
| 2    | `L`      | Left bundle branch block beat                              |
| 3    | `R`      | Right bundle branch block beat                             |
| 4    | `a`      | Aberrated atrial premature beat                            |
| 5    | `V`      | Premature ventricular contraction                          |
| 6    | `F`      | Fusion of ventricular and normal beat                      |
| 7    | `J`      | Nodal (junctional) premature beat                          |
| 8    | `A`      | Atrial premature contraction                               |
| 9    | `S`      | Premature or ectopic supraventricular beat                 |
| 10   | `E`      | Ventricular escape beat                                    |
| 11   | `j`      | Nodal (junctional) escape beat                             |
| 12   | `/`      | Paced beat                                                 |
| 13   | `Q`      | Unclassifiable beat                                        |
| 14   | `~`      | Change in signal quality                                   |
| 16   | `\|`     | Isolated QRS-like artifact                                 |
| 18   | `s`      | ST change                                                  |
| 19   | `T`      | T-wave change                                              |
| 20   | `*`      | Systole                                                    |
| 21   | `D`      | Diastole                                                   |
| 22   | `"`      | Comment                                                    |
| 23   | `=`      | Measurement                                                |
| 24   | `p`      | P-wave peak                                                |
| 25   | `B`      | Left or right bundle branch block beat                     |
| 26   | `^`      | Non-conducted pacer spike                                  |
| 27   | `t`      | T-wave peak                                                |
| 28   | `+`      | Rhythm change                                              |
| 29   | `u`      | U-wave peak                                                |
| 30   | `?`      | Learning                                                   |
| 31   | `!`      | Ventricular flutter wave                                   |
| 32   | `[`      | Start of ventricular flutter or fibrillation               |
| 33   | `]`      | End of ventricular flutter or fibrillation                 |
| 34   | `e`      | Atrial escape beat                                         |
| 35   | `n`      | Supraventricular escape beat                               |
| 36   | `@`      | Link to external data (the auxiliary information is a URL) |
| 37   | `x`      | Non-conducted P-wave (blocked atrial premature beat)       |
| 38   | `f`      | Fusion of paced and normal beat                            |
| 39   | `(`      | Waveform onset                                             |
| 40   | `)`      | Waveform end                                               |
| 41   | `r`      | R-on-T premature ventricular contraction                   |

Types 15, 17 and 42 to 49 have no standard meaning.
