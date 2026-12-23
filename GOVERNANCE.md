# Governance

This document describes how the WFDB specification is maintained,
changed and released.

## Principles

- **The specification is the reference.** WFDB C, WFDB Python and
  other software are implementations of it. Where an implementation
  and the specification disagree, the specification decides, and the
  difference is reported to the implementation or corrected in the
  specification.
- **Published data stays valid.** The specification aims to accept the
  records in published databases. Where published data or widely used
  software goes beyond the written rules, the specification is changed
  explicitly, with the reasons recorded, and not as a side effect of
  another change.
- **Every change is deliberate and traceable.** Changes are reviewed,
  recorded in the [changelog](./CHANGELOG.md), and released under a
  version number.

## Maintainers

The maintainers are the members of the `@wfdb/spec-maintainers` team
on GitHub. They review and merge pull requests, decide on proposals,
and make releases. New maintainers are added, and maintainers removed,
by a decision of the maintainers.

## Decisions

Decisions are made by consensus among the maintainers, in the pull
request or issue concerned, after discussion that anyone can join.

If a maintainer still objects to a change two weeks after raising the
objection, any maintainer can call a vote. The change is accepted if a
majority of the maintainers vote for it. The vote and its result are
recorded in the pull request or issue.

## Changes

Changes are made by pull request. Each kind of change needs:

| Change    | What it is                                                                                                              | Needs                                                                                                                   |
| --------- | ----------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Editorial | Wording, examples, links and other changes that do not change what is valid or what it means.                           | Approval by one maintainer.                                                                                             |
| Normative | A change to what is valid, or to what it means.                                                                         | Approval by two maintainers, and a changelog entry.                                                                     |
| Feature   | A new encoding, container, file format or other addition that implementations need to support, such as a signal format. | A proposal discussed in an issue, then a normative change with examples, test records, and at least one implementation. |

A maintainer who wrote a pull request counts as one of its approvals.
A normative change by a maintainer therefore needs the approval of one
other maintainer, and an editorial change by a maintainer can be
merged by its author. Changes to this document are normative changes.

## Versions

The specification has its own version number, independent of any
software, following [Semantic Versioning](https://semver.org). Version
numbers describe compatibility for files and readers:

| Version | Change                                                                                                                                                                                                 |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Patch   | Wording and clarifications. What is valid, and what it means, does not change.                                                                                                                         |
| Minor   | Backward-compatible additions. Every valid file stays valid with the same meaning, and existing readers either read new files correctly or report clearly that they do not support a feature.          |
| Major   | Changes that existing files or readers cannot rely on: a field's meaning or value when not given changes, something valid becomes invalid, or files can take a form that existing readers do not read. |

A reader that reads a newer file incorrectly, without reporting it, is
a change that needs a major version, even when nothing visibly breaks.

## Releases

Released versions never change. `main` is the draft of the next
release. A release is made by a maintainer, after the maintainers
agree that it is ready, and gets:

- a git tag and a GitHub release, with notes from the changelog, and
- a DOI, so that it can be cited.
