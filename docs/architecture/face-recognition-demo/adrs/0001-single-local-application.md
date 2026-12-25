---
id: 0001
title: Build one local application
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0001: Build one local application

## Context

The PRD calls for one webcam, one operator, up to 50 people, and all face data kept on one computer.

## Decision

Build one Python application with separate modules for the known list, recognition and evaluation. The operator uses one desktop window (see ADR 0007). There is no web server and no network access at runtime.

## Consequences

- Nothing to host, and no network route to the face data.
- Downside: only one person on one computer can use it.
- Revisit for multiple cameras, remote viewing or multiple operators.

## Alternatives considered

- **Web application:** better looking and reachable remotely, but adds login, transport security and streaming that the demo does not need.
- **Cloud face recognition service:** less local computing, but sends face data off the computer, which the PRD forbids.
- **Separate services:** adds deployment and failure points with no benefit at this size.
