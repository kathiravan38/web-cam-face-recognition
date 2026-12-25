---
id: 0004
title: Store the known list in one local SQLite file
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0004: Store the known list in one local SQLite file

## Context

The system must store up to 50 people, delete a person completely, and keep face data on the computer.

## Decision

Keep names, consent dates, enrolment photos, face data and appearance records (see ADR 0005) in one SQLite file in the Windows user's private application folder. Adding or removing a person is a single transaction. Turn on SQLite's secure deletion, which overwrites deleted content. Load face data into memory and compare against everyone directly.

## Consequences

- No database server. A failed enrolment leaves nothing half-saved.
- Keeping the photos allows face data to be recomputed if the model changes.
- Downside: the file is not encrypted by the application. Anyone with access to the Windows account can read it, so the computer needs a sign-in password and device encryption.
- Downside: overwriting cannot be guaranteed on solid-state drives, and it does not reach backups or the operator's original photos.
- Revisit before any use beyond the volunteer demo.

## Alternatives considered

- **Folders of photos and data files:** easy to inspect, but deletion can leave pieces behind.
- **Vector database:** useful for very large lists, unnecessary for 50 people.
- **Face data without photos:** stores less, but everyone must be enrolled again after a model change.
- **Application-level encryption now:** stronger, but adds key handling. Required for reconsideration before real use.
