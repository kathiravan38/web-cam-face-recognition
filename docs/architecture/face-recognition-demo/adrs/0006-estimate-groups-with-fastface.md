---
id: 0006
title: Estimate groups with FastFace
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0006: Estimate groups with FastFace

## Context

The PRD requires daily totals of male, female, boy and girl, with kids under 13. SFace only compares faces and cannot estimate age or gender. An under-13 limit needs an estimated age in years, not broad age bands. The model must run on a laptop without a dedicated graphics card.

## Decision

Ask for the group when enrolling someone, and use it instead of guessing. For unknown people, use the existing `fastface-large-128` model (`model_fp32.onnx`, 14.1 MB, published under Apache 2.0) through ONNX Runtime. Combine several frames and use "not sure" for weak results. Limit use to demo and research until the training-data question is settled.

## Consequences

- No model training, and enrolled people are always counted in the group entered for them.
- The publisher reports 92.9% balanced gender accuracy on FairFace. It publishes no accuracy for boys and girls or for the under-13 limit, so both must be tested here.
- Downside: two of its training collections, UTKFace and IMDB-WIKI, are offered for non-commercial or academic research only. The Apache 2.0 licence may not be enough for commercial use.
- Downside: it is a new model with little sign of outside use, so its published results have not been confirmed by others.
- Downside: a third model and ONNX Runtime add processing time.
- Downside: gender is estimated from appearance and will be wrong for some people.
- Revisit before commercial use, or if the counting target is missed.

## Alternatives considered

- **face-lens:** trained on FairFace, with clearer terms (CC BY 4.0). Its youngest band is 0–9, so it cannot separate 12 from 13. Best choice if the limit changes to under 10 or for commercial use.
- **OpenVINO `age-gender-recognition-retail-0013`:** its documentation says it is not applicable to children.
- **FairFace original model:** its bands include 10–19, so it cannot apply an under-13 limit.
- **MiVOLO:** estimates exact age, but is a larger model and less suited to this laptop.
- **Training our own:** needs thousands of labelled faces, including children's, which raises serious consent issues.
