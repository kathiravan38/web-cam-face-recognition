---
product: face-recognition-demo
status: approved
owner: self
version: 2.3.0
last_reviewed: 2026-12-25
---

# PRD — Face Recognition Security Demo

## Problem

A security operator watching a camera has to recognise known people by memory or by comparing faces with printed photos. When several people are in view at once, this is slow, depends on who is on duty, and people are missed or mistaken for someone else. There is also no dependable record of who appeared and when, or how many men, women and children came past.

This problem statement is inferred from the stated security purpose. It has not been checked with a real security operator.

## Users

**Primary persona: security operator.** Watches one live camera and needs to know which people in view are on a known list. In v1 the project owner plays this role during the demo.

People being recognised are not users, but they are affected by every mistake. In v1 they are volunteers who have agreed to take part.

## JTBD

> "When a group of people is in front of the camera, I want to see which of them are on my known list, be alerted when they appear, and have a dated picture and simple visitor counts to look back on, so I can decide what to do without relying on memory."

## Current Alternatives

- **Memory and printed photo lists:** no setup, but unreliable with groups and long lists.
- **Commercial face recognition products:** mature, but this demo exists to show the capability under the owner's control. No product comparison has been done.

## Scope

Ranked, most important first:

1. **Known people are named and alerted on immediately.** The operator points a webcam at a group of up to 5 people. The system labels each enrolled person with their name, shows an alert message and plays a sound on the laptop within 1 second of a clear view. The sound keeps playing while a known person is in view and for at least 10 seconds after the last known person leaves. The message is shown once per appearance, not on every video frame. A new appearance starts after the person has been out of view for 30 seconds.
2. **Each known appearance is recorded.** The system saves a picture of the recognised person with their name, the date, and the times they arrived and left. Records are kept permanently until the developer deletes them. The operator can look through them.
3. **Everyone who appears is counted by group.** The system keeps daily totals of male, female, boy, girl and "not sure". Kids are under 13. For enrolled people it uses the group entered when they were added. For unknown people it estimates the group from the face.
4. **Strangers stay anonymous.** The system labels anyone not enrolled, or any uncertain match, "Unknown". It does not alert on them or save their picture or face data. Only the daily total goes up.
5. **The known list and records stay under the developer's control.** The operator adds a person with a name, a group (male, female, boy or girl) and 2 to 5 photos; the system rejects a photo with no clear face or more than one face, and warns if the name or face has already been added. Two different people may share a name: the system compares their faces and stores them separately, but does not save the same person twice under one name. The developer can delete one record, or remove a person completely, which deletes their photos, face data and saved pictures.

### What happens when someone appears

| | Person who has been added | Unknown person |
|---|---|---|
| Name on screen | Yes | "Unknown" |
| Alert message | Yes, aiming for within 1 second | No |
| Alert sound | Yes, starting with the message. It keeps playing until at least 10 seconds after the person leaves | No |
| Picture, name, date, arrival and leaving times saved | Yes, permanently | No |
| Added to the daily count | Yes, using the group entered when they were added | Yes, using an estimated group |

Counts are visits, not different people. Someone who comes back after more than 30 seconds out of view is counted again.

Accuracy is measured with a repeatable test before the demo; see Success Metrics.

## Non-goals

- **No CCTV in v1.** Faces are often small, angled and poorly lit, which would hide whether recognition itself works. CCTV is the next phase, once webcam targets are met.
- **No decisions based on estimated group.** Counts are for information only, because estimates will sometimes be wrong. The system never alerts on or treats someone differently because of their estimated group.
- **No phone, email or internet alerts.** Alerts stay on the laptop, so no names or pictures leave it.
- **No automatic security action.** The system does not unlock doors, call anyone or accuse anyone. The operator makes every decision, because a wrong name can harm a real person.
- **No protection against photos or screens held up to the camera.** v1 can be fooled this way, so it must not be used for access control.
- **No recognition of people who have not agreed.** This includes building the known list from social media or other scraped photos.
- **No face recognition model trained from scratch.** 50 people's photos are far too few. v1 uses an existing pre-trained model.
- **No movement tracking or continuous video recording.** The system saves one picture per appearance, not a video or a route.

## Constraints

- Up to 50 enrolled people, one webcam, up to 5 faces in view.
- Camera at about face height, people within about 3 metres, normal indoor lighting.
- Runs on one ordinary computer. Photos, face data and saved pictures stay on that computer.
- Every enrolled person agrees before being added. A parent or guardian agrees for a child. They are told that their picture, name, date, and arrival and leaving times are saved permanently, and can ask to be removed.
- Saved pictures show only the recognised person's face area, to avoid keeping pictures of others in view.
- Saved records and daily totals have no automatic expiry.
- People near the camera are told that it recognises enrolled people and counts everyone, for example with a sign.
- To avoid counting an unknown person twice, their face data may be held in memory for up to 30 seconds. It is never written to disk.
- Face data is legally sensitive in many places. The rules for the place of use must be checked before any use beyond the demo.
- The chosen model's licence must permit the intended use. Some pre-trained face models allow only non-commercial research.
- The laptop for v1 has an Intel i5-1334U processor, 8 GB of memory, a built-in webcam and no dedicated graphics card.
- Budget and deadline have not been given.

## Models and Downloads

v1 uses existing models. None is trained for this project, because up to 50 people with a few photos each is far too little data, and the laptop is not suited to training. Adding a person needs only their photos.

| Model | What it does | Why it was chosen | Published licence |
|---|---|---|---|
| YuNet | Finds faces in the camera image | Very small and built to work with OpenCV | MIT |
| SFace | Works out whose face it is | Small, works with OpenCV, and its licence allows commercial use | Apache 2.0 |
| FastFace (`fastface-large-128`) | Estimates age and gender for the counts | Estimates age in years, which the under-13 limit needs | Apache 2.0, but see below |

**FastFace is for demo and research use only for now.** Some of its training photos were offered for research only. Commercial use needs a different model or legal advice. SFace's training data should also be reviewed before commercial use.

These downloads total about 131 MB, plus a few small supporting packages. They are installed in a separate environment for this project.

| File | Source | Size |
|---|---|---|
| OpenCV 4.14.0.94 | PyPI | 41.2 MB |
| ONNX Runtime 1.32.0 (runs FastFace) | PyPI | 16.7 MB |
| NumPy 2.5.5 | PyPI | 12.6 MB |
| Pillow 13.0.0 | PyPI | 7.3 MB |
| SFace model | OpenCV Zoo on GitHub | 38.7 MB |
| YuNet model | OpenCV Zoo on GitHub | 0.2 MB |
| FastFace model | Hugging Face | 14.1 MB |

The reasons and rejected alternatives are in the [technical design](../../architecture/face-recognition-demo/system-design.md).

## Assumptions

- `unvalidated` An existing pre-trained model meets the accuracy targets for this group without custom training.
- `unvalidated` Two to five clear photos per person are enough.
- `unvalidated` The available computer can label 5 faces quickly enough without a dedicated graphics card.
- `unvalidated` At least 10 people will agree to be enrolled, and at least 5 more will agree to act as unknown people in testing.
- `unvalidated` An existing model can separate under-13s from older people well enough for useful counts.
- `unvalidated` Volunteers will include children, with a parent or guardian's agreement, so that boy and girl counts can be tested.
- `unvalidated` A webcam demo is convincing to the intended security audience.

## Risks

- **Wrong person named** (`high`). In security, a false match can lead to someone being wrongly stopped. *Mitigation:* prefer "Unknown" over a weak match, set the matching threshold from test results, and keep the operator in charge.
- **Uneven accuracy between groups of people** (`high`). Face recognition can perform worse for some skin tones, ages and genders, and a small test may hide it. *Mitigation:* test with a varied group, look at results per person, and state the test's limits in the demo.
- **Demo used as a real security system** (`high`). It has no spoofing protection, CCTV testing or legal review. *Mitigation:* present it as a demo and require the open questions below to be resolved first.
- **Permanent picture records** (`high`). Records build up into a history of where named people were and when. Some privacy laws limit how long such data can be kept, and a leak becomes more harmful over time. *Mitigation:* tell people before enrolment, make deletion easy, and confirm the legal retention limit before real use.
- **Wrong name saved permanently** (`high`). A false match becomes a lasting false record. *Mitigation:* let the operator compare the saved picture with the enrolment photo, and let the developer delete wrong records.
- **Wrong group counted** (`high` likelihood, `med` severity). Guessing age and gender from a face is unreliable near age 13, and research finds gender harder to judge for young children than for adults. *Mitigation:* use the entered group for enrolled people, use "not sure" for weak estimates, report accuracy for kids separately, and present totals as estimates.
- **Leak of face data** (`med`). Unlike a password, a face cannot be changed. *Mitigation:* local storage only, restricted access, and full deletion on removal.
- **Webcam results do not carry over to CCTV** (`med`). *Mitigation:* make no CCTV claims until tested on footage from the real camera position.

## Distribution and Adoption

v1 is a captive demo, not a product launch:

1. **Owner test:** the owner enrols 2–3 volunteers and confirms the whole workflow.
2. **Measured test:** at least 10 enrolled and 5 unenrolled volunteers.
3. **Demo:** shown to the security audience with the measured results.
4. **Decision:** choose whether to continue to a CCTV pilot, change direction or stop.

## Success Metrics

Measured in the test with at least 10 enrolled and 5 unenrolled volunteers, under the conditions in Constraints. A "test appearance" is one person entering the camera's view once. Targets are proposed starting points.

| Metric | Unit | Target | Timeframe | Measurement source |
|---|---|---|---|---|
| Enrolled people correctly named | % of enrolled test appearances | ≥ 95 | Before the demo, over at least 100 appearances | Test results compared with a hand-kept list |
| Wrong name shown, for enrolled or unenrolled people | % of all test appearances | ≤ 1 | Before the demo, over at least 200 appearances | Same test |
| Recognised appearances that produce exactly one alert message, with the sound starting, within 1 second of a clear view, and one correct dated record | % of recognised test appearances | ≥ 95 | Before the demo, over at least 100 appearances, some with 5 faces in view | System timing log and saved records compared with a hand-kept list |
| Unknown people counted once and in the correct group, with kids also reported separately | % of unenrolled test appearances | ≥ 85 | Before the demo, over at least 100 appearances | Daily totals and test log compared with a hand-kept list |

## Open Questions

| Question | Working answer for v1 | Owner | Decide by |
|---|---|---|---|
| In real security use, will the people on the known list be told, and what is the legal basis if they have not agreed? | Consenting volunteers only | Project owner | Before enrolling anyone who is not a volunteer |
| Where would the system be used, which privacy laws apply there, and do they allow permanent storage? | Private demo only; records kept until the developer deletes them | Project owner, with legal advice | Before any CCTV or live-site pilot |
| Will this be sold or used by a business? The group model was partly trained on research-only photo collections. | Demo and research use only | Project owner | Before any commercial use |

## Out of scope (future)

- One CCTV camera at an entrance, positioned so people face it.
- Counting male, female, boys and girls on CCTV.
- Alerts to a phone.
- Detection of photos and screens held up to the camera.
- Operator review and correction of uncertain matches.
- More cameras or more than 50 people.

## Omitted sections

- **Why Now:** no deadline or external trigger was given.
