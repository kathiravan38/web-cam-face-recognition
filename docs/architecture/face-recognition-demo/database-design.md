---
product: face-recognition-demo
status: approved
owner: self
system_design: system-design.md
version: 0.1.0
last_reviewed: 2026-12-25
---

# Database Design — Face Recognition Security Demo

## Overview

All saved data is in one SQLite file on the laptop, in the Windows user's private application folder ([ADR 0004](adrs/0004-one-local-sqlite-file.md)). There is no database server, and nothing is sent over the internet.

The database has four tables:

| Table | What it holds | About how many rows |
|---|---|---|
| person | Each known person | Up to 50 |
| photo | The 2 to 5 photos of each person, with their face numbers | Up to 250 |
| visit | Each visit by a known person, with one picture | Grows every day; kept until deleted |
| daily_count | Anonymous visitor totals | Up to 5 a day |

```mermaid
erDiagram
    person ||--|{ photo : "has 2 to 5"
    person ||--o{ visit : "makes"
    daily_count
```

The daily_count table is not linked to anyone on purpose, so a total can never be traced back to a person.

## Decisions

These answers were given by the project owner on 2026-12-25:

| Question | Decision |
|---|---|
| Which details are kept about a person? | Only name, group, photos and agreement date |
| Can two people have the same name? | Yes. The app compares their faces first and stores different people separately |
| Which times are saved for a visit? | Arrival and leaving |
| How detailed are the counts? | One total per group per day |

## Tables

### person

| Column | Type | Rule | Meaning |
|---|---|---|---|
| person_id | INTEGER | Primary key, never reused | Hidden number that identifies the person |
| name | TEXT | Required, not blank | Name shown on screen; may be shared by two people |
| group_name | TEXT | male, female, boy or girl | Used for the daily count |
| agreed_on | TEXT | Required | Date the person, or a child's parent or guardian, agreed |
| added_at | TEXT | Required | Date and time they were added |

### photo

| Column | Type | Rule | Meaning |
|---|---|---|---|
| photo_id | INTEGER | Primary key | Identifies the photo |
| person_id | INTEGER | Must exist in person | Whose photo it is |
| image | BLOB | Required | The photo itself |
| face_data | BLOB | Exactly 512 bytes | The 128 numbers from SFace, 4 bytes each |
| model_name | TEXT | Required | Model that made the numbers, so they can be made again if the model changes |

### visit

| Column | Type | Rule | Meaning |
|---|---|---|---|
| visit_id | INTEGER | Primary key | Identifies the visit |
| person_id | INTEGER | Must exist in person | Who came |
| arrived_at | TEXT | Required; one visit per person at the same moment | When they were first recognised |
| left_at | TEXT | Empty until they leave; never before arrived_at | When they were last seen |
| picture | BLOB | Required | Picture of their face area only |

### daily_count

| Column | Type | Rule | Meaning |
|---|---|---|---|
| day | TEXT | Primary key, with group_name | Date, such as 2026-12-25 |
| group_name | TEXT | male, female, boy, girl or not_sure | Group counted |
| total | INTEGER | 1 or more | Number of visits that day |

Dates are saved as `2026-12-25`. Times also include the time zone, such as `2026-12-25T14:32:08+05:30`.

## People with the same name

When someone is added, the app compares the new photos with everyone already saved:

| Name | Face | What the app does |
|---|---|---|
| New | New | Saves the person |
| Already used | Different | Says that the name is already used, then saves a separate person with their own person_id |
| Already used | Same | Says that this person is already saved, and does not save them twice |
| New | Matches someone saved | Warns and shows the existing name; the operator decides |

Two people with the same name would look the same on screen. When a name is shared, the app therefore adds the person's number, such as "Ravi (#4)" and "Ravi (#9)", on the live screen, in alerts and in History.

The face check can make mistakes, for example with twins. If it wrongly says that a new person is already saved, the operator can use better photos or a slightly different name.

## Rules for saving

- **Adding a person:** the person and all their photos are saved together, or nothing is saved. The app checks that there are 2 to 5 photos and no more than 50 people.
- **Arrival:** when a known person is confirmed, one visit is saved with the picture and arrival time.
- **Leaving:** after 30 seconds out of view, left_at is set to the time they were last seen, not 30 seconds later. If they return sooner, the same visit continues.
- **Pressing Stop:** open visits are given the time each person was last seen.
- **Crash or power cut:** left_at stays empty, and History shows "Leaving time not recorded". The app never guesses a time.
- **Counting:** each visit adds 1 to that day's total for the group. A visit that passes midnight counts on the day it began.
- **Unknown people:** only the daily total changes. No picture, face data or time is saved.

## Deleting

| Action | What is deleted | What stays |
|---|---|---|
| Delete one visit | That visit and its picture | The person, other visits and daily totals |
| Remove a person | The person, their photos, face data, visits and pictures | Daily totals, which are anonymous |

Deleted content is overwritten in the file. This cannot be guaranteed on a solid-state drive, and it does not reach backups or the original photos.

## Database definition

```sql
PRAGMA foreign_keys = ON;    -- set each time the app opens the file
PRAGMA secure_delete = ON;   -- set each time the app opens the file
PRAGMA user_version = 1;     -- version of this design

CREATE TABLE person (
  person_id  INTEGER PRIMARY KEY AUTOINCREMENT,
  name       TEXT NOT NULL CHECK (trim(name) <> ''),
  group_name TEXT NOT NULL
             CHECK (group_name IN ('male','female','boy','girl')),
  agreed_on  TEXT NOT NULL,
  added_at   TEXT NOT NULL
) STRICT;

CREATE TABLE photo (
  photo_id   INTEGER PRIMARY KEY,
  person_id  INTEGER NOT NULL
             REFERENCES person(person_id) ON DELETE CASCADE,
  image      BLOB NOT NULL,
  face_data  BLOB NOT NULL CHECK (length(face_data) = 512),
  model_name TEXT NOT NULL
) STRICT;

CREATE TABLE visit (
  visit_id   INTEGER PRIMARY KEY,
  person_id  INTEGER NOT NULL
             REFERENCES person(person_id) ON DELETE CASCADE,
  arrived_at TEXT NOT NULL,
  left_at    TEXT,
  picture    BLOB NOT NULL,
  UNIQUE (person_id, arrived_at),
  CHECK (left_at IS NULL
         OR julianday(left_at) >= julianday(arrived_at))
) STRICT;

CREATE TABLE daily_count (
  day        TEXT NOT NULL,
  group_name TEXT NOT NULL
             CHECK (group_name IN
                    ('male','female','boy','girl','not_sure')),
  total      INTEGER NOT NULL CHECK (total > 0),
  PRIMARY KEY (day, group_name)
) STRICT;

CREATE INDEX photo_by_person ON photo(person_id);
CREATE INDEX visit_by_time   ON visit(arrived_at);
```

The UNIQUE rule on visit means that retrying a failed save cannot store the same visit twice.

## Size

At an assumed 100 KB a picture and 100 visits a day, the file grows by about 3.7 GB a year. Face numbers take almost no space: 250 photos need about 128 KB. The app checks free disk space when it starts.

## Privacy

- Leaving times show how long a person stayed, which says more about them than arrival alone. People must be told this before they agree.
- The file is not encrypted by the app. The laptop needs a Windows password and device encryption.
- Privacy law must be checked before any use beyond the demo, because visits are kept until someone deletes them.
