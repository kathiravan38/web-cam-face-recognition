---
product: face-recognition-demo
status: approved
owner: self
prd: ../../product/face-recognition-demo/PRD.md
version: 0.6.0
last_reviewed: 2026-12-25
---

# System Design — Face Recognition Security Demo

## Overview

One operator adds consenting people from photos, then watches a live webcam view in which up to 5 people are labelled with a known name or "Unknown". When a known person appears, the system shows a message, plays a continuous alert sound and permanently saves a picture with the name, date and time. It also keeps anonymous daily totals of male, female, boy, girl and "not sure". The operator does all of this in one desktop window on one Windows computer. The design favours avoiding wrong names, simple operation and local privacy. It does not aim to support CCTV, phone alerts, access control, multiple cameras or remote use.

**Computer checked:** Intel i5-1334U, 8 GB memory, integrated graphics, HP True Vision FHD camera, Python 3.13.

**Speed measured on this computer:** about 120 ms per frame with 5 made-up faces at 1280×720, against a limit of 250 ms. This needs the two speed settings listed under Face Matcher. In short webcam tests with one or a few faces, a label settled in about 0.3 seconds. Recognition at 3 metres, group estimates and overall accuracy have not been tested.

## Architecture Style

A single local application with separate modules ([ADR 0001](adrs/0001-single-local-application.md)). The PRD's one operator, one camera and local-data rule do not justify a server or separate services. A single script would be simpler still, but the test must use exactly the same recognition code as the live view, so that code is kept separate from the window ([ADR 0007](adrs/0007-desktop-window-with-background-recognition.md)).

Three activities run at the same time inside the application: the window, the camera and recognition. Only the newest frame and labels are passed on, so a slow step causes skipped frames, not a growing delay or a frozen window. Alerts are different: each one waits in line until the window has shown it, so none is skipped.

## Bounded Contexts

| Name | Responsibility | Owned data | Dependencies | Interactions |
|---|---|---|---|---|
| Known List | Add, list and remove consenting people | Names, groups, consent dates, photos, face data | Recognition, to compute face data from photos | Supplies face data to Recognition |
| Recognition | Find faces and decide on a name or "Unknown" | Temporary face tracks, in memory only | Known List | Supplies labels to the operator, Appearance Records, Visitor Counts and Evaluation |
| Appearance Records | Alert when a known person appears and keep a dated picture | Saved pictures, names, dates and times | Recognition, Known List | Alerts the operator; lets the operator look back |
| Visitor Counts | Keep daily totals by group | Totals per day and group | Recognition, Known List | Shows totals to the operator; checked by Evaluation |
| Evaluation | Measure correct, missed and wrong names, alerts and counts | Test counts, timings and settings | Recognition | Reports results to the operator |

```mermaid
flowchart LR
    Operator([Operator]) -->|adds or removes people| KL[Known List]
    KL -->|photos to process| R[Recognition]
    R -->|face data| KL
    KL -->|known faces| R
    R -->|labels| Operator
    R -->|confirmed names| AR[Appearance Records]
    KL -->|person details| AR
    AR -->|alert and history| Operator
    R -->|each new face| VC[Visitor Counts]
    KL -->|entered group| VC
    VC -->|daily totals| Operator
    VC -->|totals| E
    R -->|labels and timings| E[Evaluation]
    E -->|results| Operator
```

## Components

### Enrolment

- **Responsibility:** add and remove people (Known List).
- **Interfaces:** add a person (name, group, consent confirmation, 2–5 photos), change a person's group, list people, remove a person.
- **Dependencies:** Face Matcher, Known List Store.
- **Inputs/outputs:** photos in; an added person or a clear rejection reason out.
- **Rules:** reject a photo with no clear face or more than one. Before saving, warn if the name already exists or the face matches someone already listed, and show the existing name. If the name exists, a different face is saved as a separate person and the same face is not saved twice. Refuse to enrol without confirmed consent. The operator changes the group when an enrolled child turns 13.
- **Persistence and consistency:** each addition or removal fully succeeds or changes nothing.
- **Scaling:** 50 people.

### Known List Store

- **Responsibility:** the only component that writes people, photos and face data.
- **Interfaces:** add, list, remove, load all face data.
- **Dependencies:** one local SQLite file ([ADR 0004](adrs/0004-one-local-sqlite-file.md)). Its tables are in the [database design](database-design.md).
- **Inputs/outputs:** person records in; person records and face data out.
- **Persistence and consistency:** immediate consistency. Recognition pauses while a person is added, changed or removed, then reloads the list before it resumes. A removed person can therefore no longer be recognised.
- **Scaling:** direct comparison with every enrolled face.

### Camera Feed

- **Responsibility:** supply the newest webcam image.
- **Interfaces:** start, latest frame, stop.
- **Dependencies:** the webcam.
- **Inputs/outputs:** video in; a frame with its capture time out.
- **Persistence and consistency:** nothing stored. Runs in the background and keeps only the newest frame.
- **Scaling:** one camera at up to 1920×1080.

### Face Matcher

- **Responsibility:** find faces, follow them between frames and decide on a label.
- **Interfaces:** face data from a photo; labels from a frame.
- **Dependencies:** YuNet and SFace models ([ADR 0002](adrs/0002-yunet-and-sface-models.md)).
- **Inputs/outputs:** image in; face position, label and score out.
- **Rules:** apply the four-part decision in [ADR 0003](adrs/0003-prefer-unknown-over-guessing.md). Find and compare faces at 1280×720. A smaller image for finding faces is the backup if the finished application is too slow.
- **Speed settings:** ask Windows not to slow this application down to save power; with power saving, the same work took about four times as long. Run SFace in ONNX Runtime with its weights removed from the input list in memory, which cuts it from about 45 ms to 8 ms per face. The results are the same and the model file is not changed.
- **Persistence and consistency:** tracks stay in memory. Face data for a face that has left view is held in memory for 30 seconds to recognise a quick return, then discarded.
- **Scaling:** 5 faces. Runs in the background. A name needs at least 3 agreeing frames within 1 second, so each frame must take no more than about 250 ms with 5 faces, leaving some time for the alert.

### Watch Session

- **Responsibility:** run one watching session in the background, from Start to Stop (Recognition).
- **Interfaces:** start, pause, stop; newest labels; waiting alerts; whether the alert sound should be on.
- **Dependencies:** Camera Feed, Face Matcher, Known List Store, Appearance Log, Visitor Counter.
- **Inputs/outputs:** frames in; labels, alerts and count updates out.
- **Rules:** works out when an appearance starts and ends, using the 30-second gap, for messages, saved pictures and counts. Turns the alert sound on when a known person is confirmed, and off 10 seconds after the last known person was seen. Pauses while the known list changes, then reloads it.
- **Persistence and consistency:** saves nothing itself.
- **Scaling:** one session at a time.

### Operator Window

- **Responsibility:** give the operator one place to watch, add people and look back.
- **Interfaces:** three screens. **Live** has video, names, alerts, today's counts and start/stop. **People** has add, change group and remove. **History** has saved pictures, counts by day and delete.
- **Dependencies:** Watch Session, Enrolment, Appearance Log, Visitor Counter.
- **Inputs/outputs:** operator clicks, frames and labels in; screen and sound out. Names in non-English scripts must display correctly.
- **Rules:** alert messages appear as a banner that does not block the video. The alert sound repeats without a break until the Watch Session turns it off, and playing it never holds up the video. Pressing Stop or closing the window ends the sound at once. Deleting asks for confirmation and says exactly what will be lost.
- **Persistence and consistency:** saves nothing itself.
- **Scaling:** one window.

### Appearance Log

- **Responsibility:** create one alert message and save one record per appearance (Appearance Records).
- **Interfaces:** record an appearance, add its leaving time, list saved appearances, delete one record.
- **Dependencies:** the same SQLite file as the Known List Store ([ADR 0005](adrs/0005-permanent-appearance-records.md)). It is the only component that writes records, except that removing a person deletes theirs too.
- **Inputs/outputs:** a confirmed name, picture and time in; an alert message for the Operator Window to show, and a saved record, out.
- **Rules:** act only on a name confirmed by the Face Matcher, never on "Unknown". Create a new message and record only after the person has been out of view for 30 seconds. When the appearance ends, save the time the person was last seen. Save only the recognised person's face area. The History screen shows the saved picture beside an enrolment photo so mistakes can be spotted.
- **Persistence and consistency:** kept permanently until the developer deletes it. Dates and times use the computer's clock and include the time zone.
- **Scaling:** at an assumed 100 KB a picture and 100 appearances a day, about 3.7 GB a year.

### Visitor Counter

- **Responsibility:** add each visitor once to a daily total (Visitor Counts).
- **Interfaces:** count a visitor, view totals by day.
- **Dependencies:** Face Matcher, Known List Store, the FastFace model ([ADR 0006](adrs/0006-estimate-groups-with-fastface.md)), the same SQLite file.
- **Inputs/outputs:** a face and its label in; one added to male, female, boy, girl or "not sure" out.
- **Rules:** for an enrolled person, use the entered group. For an unknown person, combine estimates from about 5 frames; under 13 is boy or girl. Use "not sure" when the estimates are weak or disagree, or the face is too small. Count when the person leaves view or after 5 seconds, whichever comes first, so late recognition does not count them twice. The same 30-second gap as alert messages applies.
- **Persistence and consistency:** only the date, group and total are saved. No picture, face data, exact time or estimated age is saved for unknown people.
- **Replaceable part:** the group model sits behind one small interface (face in; estimated age, gender and confidence out), so it can be replaced for commercial use without changing the counting rules.
- **Scaling:** 5 faces. Each face is estimated only a few times, not on every frame.

### Test Runner

- **Responsibility:** measure the PRD targets.
- **Interfaces:** commands for the developer only: `calibrate`, `test`, `report`. They are not in the Operator Window.
- **Dependencies:** Watch Session, Appearance Log, Visitor Counter.
- **Inputs/outputs:** the operator states who is appearing; the system records the label and time.
- **Persistence and consistency:** saves results under volunteer codes, not names or images. Alerts and records made during a test go to a temporary file that is deleted after they are checked. Calibration recordings are optional, need separate consent and are deleted after the settings are locked.
- **Scaling:** at least 200 appearances.

## Data Flow

```mermaid
sequenceDiagram
    actor Operator
    participant Operator Window
    participant Watch Session
    participant Known List Store
    participant Camera Feed
    participant Face Matcher
    participant Appearance Log
    participant Visitor Counter
    Operator->>Operator Window: press Start
    Operator Window->>Watch Session: start
    Watch Session->>Known List Store: load known face data
    loop newest frame, in the background
        Watch Session->>Camera Feed: get newest frame
        Watch Session->>Face Matcher: find and compare faces
        Face Matcher-->>Watch Session: name or Unknown
        Watch Session-->>Operator Window: newest labels
        Operator Window-->>Operator: labelled video
        opt known person newly appeared
            Watch Session->>Appearance Log: name, picture, time
            Appearance Log-->>Operator Window: alert
            Operator Window-->>Operator: message
            Appearance Log->>Appearance Log: save record
        end
        opt known person in view, or left less than 10 seconds ago
            Watch Session-->>Operator Window: keep sound on
            Operator Window-->>Operator: continuous sound
        end
        opt person not yet counted
            Watch Session->>Visitor Counter: face and label
            Visitor Counter->>Visitor Counter: add 1 to daily total
        end
    end
```

- **Adding someone:** Enrolment checks the photos, the Face Matcher computes face data, and the Known List Store saves everything together. If the name is already used, faces are compared to tell a different person from the same one.
- **Recording an appearance:** the alert comes first, then the record is saved. If saving fails, it is retried once under the same record number so it cannot be saved twice.
- **Counting:** each visit is counted once. Totals cannot be traced back to a person, so removing someone does not change past totals.
- **Removing someone:** the person, photos, face data and all their saved pictures are deleted together. The operator is reminded to delete the original photos and any backups.
- **Work in the background:** the Watch Session and Camera Feed. Only the newest frame and labels are kept. Alerts wait in order until shown. If the application closes, unshown alerts are lost but their saved records remain. All saving goes through one database connection, one change at a time.

### Alert sound

| Situation | Alert sound | Message and saved picture |
|---|---|---|
| Known person appears | Starts | One new message and picture |
| Known person stays in view | Keeps playing | Nothing new |
| Last known person leaves | Keeps playing for 10 more seconds, then stops | Nothing new |
| Same person returns within 30 seconds | Keeps playing, or starts again if it had stopped | Nothing new; it is the same appearance |
| Same person returns after 30 seconds | Starts again | One new message and picture |
| Several known people in view | One shared sound until 10 seconds after the last one leaves | One message and picture for each person |
| Only unknown people in view | None | None |

### Distance check

The PRD allows people up to about 3 metres away. With a typical webcam view of about 70°, a face at 3 metres is roughly 70 pixels wide at 1920×1080, and about 45 at 1280×720. SFace compares faces at 112×112 pixels, so distant faces are enlarged and less reliable. The camera's real view angle is unknown, so **3 metres must be tested early**.

## Failure Modes

| Component | Failure scenario | User impact | Detection | Recovery | Degradation |
|---|---|---|---|---|---|
| Face Matcher | Lookalike or poor image gives a wrong name | Operator may act on a false match | Test Runner results | Raise the threshold or improve photos | Show "Unknown" |
| Face Matcher | Face is too small, turned or dark | Known person is missed | Face-size check, missed names in tests | Move closer or improve lighting | Show "Unknown" |
| Face Matcher | Two people cross and a label moves to the wrong person | Brief wrong name | Crossing scenario in tests | Restart the decision when tracks overlap | Show "Unknown" until settled |
| Face Matcher | Photo or screen held up to the camera | Shown as the real person | Not detected in v1 | Operator checks in person | None; never use for access control |
| Face Matcher | Model file missing or altered | Cannot start | Checksum | Restore the correct file | Stop with a clear message |
| Camera Feed | Camera unplugged or used by another program | No live view | No new frame for 2 seconds | Reconnect and restart | Show "Camera unavailable", never an old image |
| Known List Store | File damaged or locked | Known people unavailable | Check at startup | Enrol again from original photos | Stop; do not run with a partial list |
| Enrolment | Wrong person's photo used | Wrong name shown consistently | Similarity warning, operator check | Remove and enrol again | Reject unclear photos |
| Appearance Log | Disk is full or saving fails | Alert appears but no picture is kept | Save error; free-space check at startup | Free space or delete records | Show "Picture not saved" and keep alerting |
| Appearance Log | False match is saved | Lasting false record against a person | Operator compares pictures on the History screen | Developer deletes the record | None; the operator must check |
| Appearance Log | Name flickers between known and "Unknown" | Repeated messages or broken sound | Alert count in tests | Adjust the 30-second gap | At most one message per person every 30 seconds; the 10-second rule keeps the sound steady |
| Appearance Log | Computer clock is wrong | Wrong date or time saved | Operator checks the time shown on screen | Correct the clock | Records keep the wrong time |
| Visitor Counter | Person near 13 is put in the wrong group | Kid and adult totals are off | Test results, with kids shown separately | Adjust the "not sure" range | Count as "not sure" |
| Visitor Counter | Child's or adult's gender is guessed wrongly | Group totals are off | Test results by group | Try another model | Count as "not sure" |
| Visitor Counter | Unknown person returns after 30 seconds | Counted as a new visit | Expected behaviour | None needed | Totals mean visits, not different people |
| Watch Session | Recognition stops working while video continues | Operator believes people are being checked when they are not | No new result for 2 seconds | Restart recognition | Show "Recognition stopped" over the video |
| Operator Window | Laptop is muted, or its volume is low | Operator does not hear the alert | Operator checks the sound before watching | Unmute or raise the volume | The message still appears on screen |
| Operator Window | A known person stays in view for a long time | Sound plays the whole time and may be ignored or switched off | Operator feedback in the demo | Press Stop | None in v1; there is no mute button |
| Operator Window | Record or person deleted by mistake | Permanent loss | Confirmation message before deleting | Add the person again; deleted pictures cannot be recovered | None; there is no password in v1 |
| Operator Window | Processing is too slow | Late labels | On-screen timing | Reduce the image size used to find faces | Skip frames |
| Test Runner | Operator records the wrong expected person | Misleading results | Operator reviews each run | Discard and repeat the run | Mark the run invalid |

## Security and Compliance

- **Access:** relies on the Windows account. There is no login or developer password in v1, by the owner's choice ([ADR 0008](adrs/0008-rely-on-windows-account.md)). The computer needs a password and device encryption.
- **Sensitive data:** photos, face data and saved pictures stay in the Windows user's private application folder, outside the project folder, so they are not accidentally shared with the code.
- **Network:** the application makes no network calls at runtime.
- **Consent:** the consent date is stored for each person, and enrolment is refused without it. A parent or guardian must agree for a child. Consent must cover permanent saving of pictures, dates, and arrival and leaving times.
- **Deletion:** the developer can delete one record or everything about a person. The PRD gives this job to the developer, but v1 does not enforce it: anyone using this Windows account can delete, after a confirmation message.
- **Retention:** unknown people only add to an anonymous daily total. Their face data is held in memory for at most 30 seconds after they leave view. Everything else is kept until the developer deletes it, as the PRD requires.
- **Audit:** saved records show appearances. They do not log who viewed or deleted a record. Test reports contain volunteer codes only.
- **Tenant isolation:** not applicable; one operator and one list.
- **Notice:** a sign near the camera should say that it recognises enrolled people and counts everyone.
- **Unresolved:** commercial use of the group model, because of its training data. The legal basis and privacy rules for real security use, including permanent storage, remain open in the PRD.

## Build Order

1. **Feasibility check, before building any screens:** measure speed with 5 faces and all three models, recognition at 1, 2 and 3 metres, and group estimates on a few volunteers. Stop and reconsider the model or distance if this fails. *Speed is measured; the 3-metre and group checks remain.*
2. Known list and the People screen.
3. Live screen with names and "Unknown".
4. Alerts, saved pictures and the History screen.
5. Group counts.
6. Calibration, final test and report.

CCTV comes later, with its own design.

## ADR Index

| ADR | Title | Status | Summary |
|---|---|---|---|
| [0001](adrs/0001-single-local-application.md) | Build one local application | proposed | No server or cloud service |
| [0002](adrs/0002-yunet-and-sface-models.md) | Use YuNet and SFace through OpenCV | proposed | Light models with permissive published licences |
| [0003](adrs/0003-prefer-unknown-over-guessing.md) | Prefer Unknown over a guessed name | proposed | Four checks before showing a name |
| [0004](adrs/0004-one-local-sqlite-file.md) | Store the known list in one local SQLite file | proposed | Simple storage and complete removal |
| [0005](adrs/0005-permanent-appearance-records.md) | Alert on known people and keep permanent appearance records | proposed | Continuous sound; one message and one picture per appearance |
| [0006](adrs/0006-estimate-groups-with-fastface.md) | Estimate groups with FastFace | proposed | Existing model for demo use; anonymous totals only |
| [0007](adrs/0007-desktop-window-with-background-recognition.md) | Use a desktop window with recognition in the background | proposed | One window that stays responsive |
| [0008](adrs/0008-rely-on-windows-account.md) | Rely on the Windows account for access | proposed | No app password; confirm before deleting |

## Omitted sections

- **Persistence Strategy:** one local file, covered in the [database design](database-design.md).
- **Operational Considerations:** one program on one computer, covered under Failure Modes.
