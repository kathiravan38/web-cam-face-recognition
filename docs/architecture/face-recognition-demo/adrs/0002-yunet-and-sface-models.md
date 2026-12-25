---
id: 0002
title: Use YuNet and SFace through OpenCV
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0002: Use YuNet and SFace through OpenCV

## Context

The computer has an Intel i5-1334U processor, 8 GB of memory and no dedicated graphics card. The model licence must permit the intended use, and no training from scratch is planned.

## Decision

Use YuNet (`face_detection_yunet_2023mar.onnx`, 0.2 MB, MIT) to find faces and SFace (`face_recognition_sface_2021dec.onnx`, 38.7 MB, Apache 2.0) to compare them. Run both on the processor through `opencv-python` 4.14.0.94. Check the model files' SHA-256 checksums before loading them.

## Consequences

- Small models, one main library, and support for both built into OpenCV.
- OpenCV documents 99.60% accuracy for SFace on the LFW benchmark, but 91.05% on CPLFW, which has more varied poses. These compare pairs of photos. They do not predict accuracy for a live group of 50 people.
- Downside: SFace is a compact model and is likely to be weaker than larger ones on small or turned faces.
- Downside: the published licences do not settle questions about the data used for training. Review this before commercial use.
- Revisit if the measured test misses the PRD accuracy targets. Changing the recognition model means recomputing all face data from the stored photos.

## Alternatives considered

- **InsightFace `buffalo_l`:** widely used, but its pre-trained models are for non-commercial research unless licensed separately. That would block a later security product.
- **AuraFace:** reported as Apache 2.0, but this was not confirmed at its source, and its bundled detector is reported as non-commercial. First candidate to investigate if SFace misses the targets.
- **OpenCV 5.1 with the newer YuNet file:** current, but its engine changed. Version 4.14 works with the fixed-shape file at any image size, according to the YuNet notes.
- **Training our own model:** 50 people's photos are far too few.
