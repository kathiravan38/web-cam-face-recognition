---
id: 0008
title: Rely on the Windows account for access
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0008: Rely on the Windows account for access

## Context

The PRD says the developer controls deletion. In v1 the owner is both developer and operator, on their own laptop. The owner chose not to have an application password.

## Decision

Add no login or password to the application. Access depends on the Windows account. Every deletion shows what will be lost and asks for confirmation. All deletion goes through the same component functions, so a password check can be added later in one place.

## Consequences

- Simplest to use and build, with no password to forget or store.
- Downside: anyone using this Windows account can view all pictures and delete people or records.
- Downside: the "developer only" rule is a working practice, not something the system enforces.
- Downside: there is no record of who deleted something.
- Must be revisited before anyone other than the owner operates the system, and before any real security use.

## Alternatives considered

- **Developer password for deleting:** recommended, because it prevents casual or accidental deletion. Not chosen by the owner for v1.
- **Password to open the application as well:** stronger, but slower to use for a single-person demo.
