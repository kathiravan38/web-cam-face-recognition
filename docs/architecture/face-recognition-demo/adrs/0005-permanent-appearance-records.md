---
id: 0005
title: Alert on known people and keep permanent appearance records
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0005: Alert on known people and keep permanent appearance records

## Context

The PRD requires an alert and a saved picture with name, date and time when a known person appears. Records are kept until the developer deletes them. A camera sees the same person in many frames each second.

## Decision

Create one alert message and one record when a known person's name is confirmed. Create another only after that person has been out of view for 30 seconds. Play the alert sound continuously while any known person is in view, and for 10 seconds after the last one leaves, as the owner asked on 2026-12-25. Add the time the person was last seen when the appearance ends. Save only the face area, in the same SQLite file as the known list. Never alert on or save an "Unknown" face. Nothing expires automatically. Deleting a person deletes their records too.

## Consequences

- The operator gets one message for each visit instead of hundreds.
- The continuous sound is hard to miss, but it can become tiring if a known person stays in view for a long time.
- Keeping records in one file means removing a person is complete, with no pictures left behind.
- Downside: permanent records become a growing history of where people were, which raises the harm from a leak and may exceed legal retention limits.
- Downside: a false match leaves a false record until someone notices and deletes it.
- Downside: a face-only picture shows less context, such as clothing or what the person was doing.
- Downside: the file keeps growing, so free disk space must be checked.
- Revisit retention before any use beyond consenting volunteers.

## Alternatives considered

- **Automatic deletion after 30 days:** better for privacy, but the owner chose permanent storage.
- **Save the full camera image:** more context, but keeps pictures of strangers who have not agreed.
- **Alert on every frame:** unusable for the operator.
- **Pictures as separate files:** easier to open directly, but can be left behind when a person is deleted.
- **Phone or email alerts:** reach the operator elsewhere, but send names off the computer.
