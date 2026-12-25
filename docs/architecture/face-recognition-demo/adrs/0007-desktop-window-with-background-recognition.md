---
id: 0007
title: Use a desktop window with recognition in the background
status: proposed
date: 2026-12-24
supersedes: null
---

# ADR 0007: Use a desktop window with recognition in the background

## Context

One operator needs live video, alerts, counts, enrolment and history on one laptop. Recognition may take a large part of a second, and a window freezes if slow work runs inside it. The owner chose a desktop window.

## Decision

Build the window with Tkinter, which is included with the installed Python. Run the camera and recognition on background threads. Only the newest frame and labels are kept, and the window reads them on a timer. Alerts wait in a queue so none is skipped. Only the window's own thread changes the screen. Keep recognition code independent of the window.

## Consequences

- No extra download, and nothing is reachable from the network.
- The window stays usable when recognition is slow.
- The Test Runner uses exactly the same recognition code as the window.
- Downside: Tkinter looks plainer than a web page or a modern interface toolkit.
- Downside: background threads need careful starting and stopping, especially when adding or removing people.
- Downside: a CCTV version watched from another computer would need a different interface.
- Revisit if remote viewing or several operators are needed.

## Alternatives considered

- **Web page on the laptop:** easier to style and extend, but needs a local server, video streaming and a login.
- **Qt desktop toolkit:** looks more modern, but adds a large download and licence terms to check.
- **Typed commands with a video window:** fastest to build, but poor for showing others.
- **Recognition inside the window's own loop:** simpler, but freezes the window.
