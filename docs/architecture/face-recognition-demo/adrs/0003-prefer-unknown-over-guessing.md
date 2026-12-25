---
id: 0003
title: Prefer Unknown over a guessed name
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0003: Prefer Unknown over a guessed name

## Context

A wrong name is the most serious failure in a security setting. The PRD allows wrong names in at most 1% of test appearances. Each face is compared with up to 50 people, so there are more chances of a false match than when comparing two photos.

## Decision

Show a name only when all of these hold:

1. The face is large enough to compare.
2. The best similarity score reaches a threshold.
3. The best person is clearly ahead of the second-best person.
4. The same person wins in at least 3 of the last 5 processed frames for that face.

Otherwise show "Unknown". Start from OpenCV's published cosine threshold of 0.363, then set the threshold and lead from calibration recordings of consenting volunteers. Lock the settings before the final test, and do not tune on the final test.

## Consequences

- Fewer wrong names from single bad frames and lookalikes.
- Downside: some enrolled people will show as "Unknown", especially when turned or far away.
- Downside: needing several frames adds delay, which counts towards the 1-second target.
- Revisit the numbers whenever the camera, model or group changes.

## Alternatives considered

- **Always show the closest person:** simple, but gives every stranger a name.
- **Published threshold only:** set on a photo-pair benchmark, not on this camera or a list of 50.
- **Train a classifier on the enrolled people:** needs retraining for each new person and handles strangers poorly.
