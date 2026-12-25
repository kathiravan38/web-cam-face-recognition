---
product: face-recognition-demo
document: Software Requirements Specification
status: approved
owner: self
prd: ../../product/face-recognition-demo/PRD.md
system_design: ../../architecture/face-recognition-demo/system-design.md
version: 0.5.0
last_reviewed: 2026-12-25
---

# Software Requirements Specification — Face Recognition Security Demo

## 1. Introduction

This document lists what version 1 must do and how to check it. The [PRD](../../product/face-recognition-demo/PRD.md) explains why, and the [system design](../../architecture/face-recognition-demo/system-design.md) explains how.

**In version 1:** one webcam on one Windows laptop. The software names known people, alerts the operator, saves a dated picture and counts visitors by group.

**Not in version 1:** CCTV, phone or internet alerts, door control, video recording, or detection of photos held up to the camera.

| Term | Meaning |
|---|---|
| Known person | Someone who agreed and was added with a name, group and photos |
| Unknown person | Anyone not added, or whose match is uncertain |
| Appearance | One visit, ending when the person has been out of view for 30 seconds |
| Group | Male, female, boy, girl or "not sure"; boy and girl mean under 13 |

## 2. Operating Conditions

- Windows 11 laptop with an Intel i5-1334U, 8 GB memory and no dedicated graphics card
- Built-in webcam at about face height, in normal indoor light
- Up to 5 people in view, within about 3 metres
- Up to 50 known people
- Internet needed only for installation

## 3. Functional Requirements

All of these are required for version 1.

### 3.1 Adding and removing people

| ID | The software shall | How to check |
|---|---|---|
| FR-01 | Add a person with a name, a group (male, female, boy or girl) and 2 to 5 photos of that person alone. | Add people with 2 and 5 photos; try 1 and 6 |
| FR-02 | Add a person only after the operator confirms that they agreed, or that a parent or guardian agreed for a child. Save the date. | Try without confirming |
| FR-03 | Reject a photo with no clear face or more than one face, and say why. | Try both kinds of photo |
| FR-04 | Warn before saving if the name already exists, or if the face matches a known person, and show that person's name. If the name exists, compare the faces: save a different person separately, but do not save the same person twice. When two people share a name, show a number with it. | Add the same name with a different face, then with the same face; add a known face under a new name |
| FR-05 | List known people and allow their group to be changed. | Change a group |
| FR-06 | Remove a person with all their photos, face data and saved pictures. | Remove someone; they must show as "Unknown" |

### 3.2 Live screen

| ID | The software shall | How to check |
|---|---|---|
| FR-07 | Start and stop the webcam view. | Press Start and Stop |
| FR-08 | Check every face in a group separately, and identify each known person even when unknown people are beside them. | Show a mixed group of 5 |
| FR-09 | Show the person's name on each known face, but only when the match is strong, clear and steady over several frames. | Known people appear |
| FR-10 | Show "Unknown" on every other face. | Unknown people appear |

### 3.3 Alerts and saved pictures

| ID | The software shall | How to check |
|---|---|---|
| FR-11 | Show a message with the known person's name, once per appearance. Play the alert sound continuously while any known person is in view, and for at least 10 seconds after the last one leaves. If several known people appear, show a message for each one. | Stay in view, leave and time the sound, then return; bring in three known people |
| FR-12 | Save one picture of the known person's face with their name, date, and arrival and leaving times for each appearance. | Compare saved pictures with a written list |
| FR-13 | Never alert on, or save a picture or face data of, an unknown person. | Inspect the saved data |
| FR-14 | Show saved pictures in History beside a photo from when the person was added. | Open History |
| FR-15 | Keep saved pictures until someone deletes them. Before deleting a picture or person, say what will be lost and ask for confirmation. | Delete one of each |

### 3.4 Counting

| ID | The software shall | How to check |
|---|---|---|
| FR-16 | Count each appearance once, in that day's total for its group. | Compare totals with a written list |
| FR-17 | Use the entered group for known people and an estimated group for unknown people. Use "not sure" when the estimate is weak. | Test both kinds of people |
| FR-18 | Show today's totals on the live screen and earlier days in History. State that totals are visits and may include estimates. | Open both screens |

### 3.5 Testing

| ID | The software shall | How to check |
|---|---|---|
| FR-19 | Give the developer a test report comparing results with who actually appeared. Use codes instead of names, show kids separately, and keep test data apart from normal data. | Run a test and inspect the report |

## 4. Screens

| Screen | Contents |
|---|---|
| Live | Video with a name or "Unknown" on each face, alerts, today's totals, Start and Stop |
| People | Known people, add, change group, remove |
| History | Saved pictures with name, date, arrival and leaving times; earlier totals; delete |

Example of the live screen with three people in view:

```text
+------------------------------------------------------+
|  ALERT: Asha is here                        14:32:08 |
+------------------------------------------------------+
|                                                      |
|      Asha            Unknown            Ravi         |
|    +------+         +------+          +------+       |
|    | face |         | face |          | face |       |
|    +------+         +------+          +------+       |
|                                                      |
+------------------------------------------------------+
| Today: Male 4  Female 6  Boy 1  Girl 2  Not sure 1   |
| [Start]  [Stop]                                      |
+------------------------------------------------------+
```

The alert for Ravi appears next. Names in non-English scripts must display correctly.

## 5. Saved Data

| Data | Kept until |
|---|---|
| Known person: name, group, agreement date, photos, face data | The person is removed |
| Saved picture: known person, date, arrival and leaving times | The picture or person is deleted |
| Daily totals: date, group and number | No automatic expiry; not linked to any person |
| Unknown person's face data | Never saved; held in memory for up to 30 seconds after they leave |

## 6. Non-Functional Requirements

### 6.1 Accuracy and speed

These are targets, not results. Test them with at least 10 known and 5 unknown volunteers.

| ID | Requirement | Target | Appearances to test |
|---|---|---|---|
| NFR-01 | Known people named correctly | At least 95% | At least 100 |
| NFR-02 | Wrong name shown to anyone | At most 1% | At least 200 |
| NFR-03 | One alert message, with the sound starting, within 1 second of a clear view, and one correct saved picture | At least 95% | At least 100, some with 5 people |
| NFR-04 | Unknown people counted once in the correct group | At least 85% | At least 100 |

### 6.2 Privacy and reliability

| ID | The software shall | How to check |
|---|---|---|
| NFR-05 | Work without any network connection, and make none while running. | Run with the internet off; monitor connections |
| NFR-06 | Keep personal data in the Windows user's private application folder, and never write names, pictures or face data to error logs. | Inspect the files |
| NFR-07 | Show a clear message if the camera, recognition or saving stops working, or a needed file is missing, damaged or changed. Never show an old image as live. | Cause each problem |
| NFR-08 | Keep responding while recognition runs. If the laptop is slow, skip video frames but never skip an alert. | Run with 5 people in view |

## 7. Owner's Responsibilities

- Tell known people that their picture, name, date, and arrival and leaving times are kept permanently, and that they can ask to be removed.
- Put a sign near the camera saying that it recognises known people and counts everyone.
- Protect the laptop with a Windows password and device encryption. Version 1 has no password of its own, so anyone using the Windows account can see and delete everything.
- Check who a person is before acting on an alert.
- Do not use version 1 to control access to a place.

## 8. Acceptance

Version 1 is accepted when every requirement passes its check, NFR-01 to NFR-04 meet their targets, and these examples work:

| Example | Expected result |
|---|---|
| A known person appears | Name, one message, continuous sound, one saved picture, one count |
| A known person stands with four unknown people | The known person's name on their face and "Unknown" on the other four |
| A known person leaves for less than 10 seconds and returns | The sound keeps playing; nothing else new |
| A known person leaves for more than 30 seconds and returns | Sound stops at least 10 seconds after they leave; new message, sound, picture and count when they return |
| An unknown person appears | "Unknown" and one count; nothing else is saved |
| The same name is added with a different face | Warning that the name exists, then a separate person is saved |
| The same name is added with the same face | Message that this person is already saved; nothing new is saved |
| A known person's face is added under a new name | Warning that shows the existing name |

## 9. Link to the PRD

| PRD outcome | Requirements |
|---|---|
| 1. Known people are named and alerted on immediately | FR-07 to FR-11, NFR-01 to NFR-03, NFR-07, NFR-08 |
| 2. Each known appearance is recorded | FR-12, FR-14, FR-15 |
| 3. Everyone who appears is counted by group | FR-16 to FR-18, NFR-04 |
| 4. Strangers stay anonymous | FR-10, FR-13, NFR-05 |
| 5. The known list and records stay under the developer's control | FR-01 to FR-06, FR-15, NFR-06 |
| Accuracy is measured before the demo | FR-19, NFR-01 to NFR-04 |

## 10. Technology and Models

These choices fit four facts: the laptop has no dedicated graphics card, face data must stay on it, there are at most 50 known people, and version 1 is a demo for one operator.

### 10.1 Models

Version 1 uses existing models and trains none. Training a face model needs many thousands of people's photos, and this project has up to 50 people with 2 to 5 photos each. With an existing model, a person can be recognised as soon as their photos are added.

| Model | What it does | Why we chose it | Considered instead |
|---|---|---|---|
| YuNet | Finds each face in the camera image | Very small, works directly with OpenCV, and its MIT licence allows commercial use | RetinaFace, SCRFD, MTCNN |
| SFace | Compares a face with known people to find the name | Small, works directly with OpenCV, and its Apache 2.0 licence allows commercial use | InsightFace buffalo_l: its ready-made models are for non-commercial research unless licensed. AuraFace: next to check if SFace misses its target |
| FastFace (fastface-large-128) | Estimates age and gender for the counts | Small, and estimates age in years, which the under-13 limit needs | OpenVINO age model: not suitable for children. face-lens: its youngest group is 0 to 9, so it cannot use an under-13 limit |

FastFace is published under Apache 2.0, but some of its training photos were for research only. Use it for demo and research only. Commercial use needs a different model or legal advice. Review SFace's training data before commercial use too.

### 10.2 Technical stack

| Part | Technology | Why we chose it | Considered instead |
|---|---|---|---|
| Language | Python 3.13 | Already on the laptop, quick to build with, and has strong support for face models | C++, C#, Java |
| Camera and images | OpenCV 4.14 | One library reads the webcam and runs YuNet and SFace | MediaPipe, GStreamer |
| Running FastFace | ONNX Runtime 1.32 | Runs the model without a graphics card | PyTorch: much larger, and mainly needed for training |
| Matching faces | NumPy 2.5 | Quick enough for 50 people | FAISS, Chroma: made for much larger lists |
| Desktop window | Tkinter | Comes with Python, so nothing extra to download | PySide6: more modern, but a larger download. Web page: needs a local server and a login |
| Names and pictures | Pillow 13 | Shows pictures and can draw names in non-English scripts with a suitable font | OpenCV drawing |
| Alert sound | winsound | Comes with Python on Windows | pygame |
| Database | SQLite | One local file with no database server to manage | PostgreSQL, MySQL, MongoDB |
| Background work | Python threads | Keeps the window responsive while faces are checked | Separate processes |
| Code testing | pytest | Short, clear automatic tests | unittest |

Speed and accuracy on this laptop have not been tested. The first test will confirm or change the model choices.

## 11. Open Issues

- Speed with 5 people and recognition at 3 metres are untested. Test them before building the screens.
- Using only 2 photos may reduce accuracy. Compare 2 and 5 photos in the first test.
- FastFace, the group model, is for demo and research use only.
- Check privacy law, including permanent storage, before any use beyond the demo.
