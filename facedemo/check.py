"""Accuracy tests for the developer. Uses the same recognition as the app.

  python -m facedemo.check codes       list the code of each known person
  python -m facedemo.check calibrate   choose the match settings (known and unknown volunteers)
  python -m facedemo.check test        record what the app does for each appearance
  python -m facedemo.check report      compare the results with the targets

Results hold codes only: P4 is known person number 4, and unknown volunteers are U1-male,
U2-girl and so on. No names, pictures or face data are kept. Test visits go to a temporary
copy of the database, which is deleted afterwards, so normal records and totals do not change.
"""
import argparse
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

import numpy as np

from .engine import Engine, ask_for_full_speed
from .session import Session
from .settings import DATA, GROUPS, Tuning
from .store import Store


def read_codes(text, groups):
    """'P4, U1-girl' -> [('P4', 'known', 4, 'male'), ('U1', 'unknown', None, 'girl')]"""
    result = []
    for part in text.replace(",", " ").split():
        code, _, group = part.partition("-")
        code, group = code.upper(), group.lower()
        if code[:1] == "P" and code[1:].isdigit() and int(code[1:]) in groups:
            result.append((code, "known", int(code[1:]), groups[int(code[1:])]))
        elif code[:1] == "U" and code[1:].isdigit() and group in GROUPS:
            result.append((code, "unknown", None, group))
        else:
            raise ValueError(f"Not understood: {part}. Use P4 for a known person or U1-girl for an unknown one.")
    if not result:
        raise ValueError("Type at least one code.")
    if len({r[0] for r in result}) != len(result):
        raise ValueError("The same code was typed twice.")
    return result


def copy_known_list(source, target):
    """A temporary copy with the known people but no visits or totals."""
    with closing(sqlite3.connect(source)) as a, closing(sqlite3.connect(target)) as b:
        a.backup(b)
        b.execute("DELETE FROM visit")
        b.execute("DELETE FROM daily_count")
        b.commit()


def judge(people, alerts, visits, totals):
    """One appearance test: what was expected against what the app did."""
    expected = {p[2]: p for p in people if p[1] == "known"}
    strangers = [p for p in people if p[1] == "unknown"]
    shown = [person_id for person_id, _ in alerts]
    wrong = [i for i in set(shown) if i not in expected]
    extra = dict(totals)  # what is left after the known people is for the unknown ones
    for person_id in set(shown) & set(expected):
        group = expected[person_id][3]
        extra[group] = extra.get(group, 0) - 1
    rows = []
    for code, kind, person_id, group in people:
        row = {"code": code, "kind": kind, "group": group}
        if kind == "known":
            row["named"] = person_id in shown
            row["on_time"] = [d <= 1 for i, d in alerts if i == person_id] == [True] and visits.count(person_id) == 1
        else:
            row["counted"] = extra.get(group, 0) == sum(p[3] == group for p in strangers)
        rows.append(row)
    return {"people": rows, "wrong_names": len(wrong)}


def run_trial(engine, folder, tuning, people, wait, open_source=None):
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "test.db"
        copy_known_list(folder / "face-demo.db", path)
        store = Store(path)
        session = Session(engine, store, tuning, open_source)
        try:
            session.start()
            wait(session)
            trouble = session.trouble()
        finally:
            session.stop()
        alerts = []
        while not session.alerts.empty():
            alert = session.alerts.get()
            alerts.append((alert.person_id, alert.delay))
        visits = [v[1] for v in store.visits()]
        totals = {}
        for _, day in store.all_totals():
            for group, total in day.items():
                totals[group] = totals.get(group, 0) + total
        store.close()
    if trouble:
        raise RuntimeError(trouble)
    return judge(people, alerts, visits, totals)


def share(rows, key):
    return (100 * sum(r[key] for r in rows) / len(rows), len(rows)) if rows else (None, 0)


def report(trials):
    rows = [r for t in trials for r in t["people"]]
    known, unknown = ([r for r in rows if r["kind"] == k] for k in ("known", "unknown"))
    kids = [r for r in unknown if r["group"] in ("boy", "girl")]
    wrong = (100 * sum(t["wrong_names"] for t in trials) / len(rows), len(rows)) if rows else (None, 0)
    lines = [f"{'Check':<46}{'Result':>8}{'Target':>9}{'Tested':>8}{'Needed':>8}"]

    def line(title, result, target, needed, good):
        value, count = result
        verdict = "" if value is None else ("  meets target" if good(value) else "  MISSES target") + ("" if count >= needed else " (too few tests)")
        lines.append(f"{title:<46}{'-' if value is None else f'{value:.1f}%':>8}{target:>9}{count:>8}{needed:>8}{verdict}")

    line("Known people named", share(known, "named"), ">= 95%", 100, lambda v: v >= 95)
    line("Wrong name shown", wrong, "<= 1%", 200, lambda v: v <= 1)
    line("One alert in 1 second and one saved picture", share([r for r in known if r["named"]], "on_time"), ">= 95%", 100, lambda v: v >= 95)
    line("Unknown people counted in the right group", share(unknown, "counted"), ">= 85%", 100, lambda v: v >= 85)
    value, count = share(kids, "counted")
    lines.append(f"{'  of these, boys and girls':<46}{'-' if value is None else f'{value:.1f}%':>8}{'':>9}{count:>8}")
    lines += ["", "Each person:"]
    for code in sorted({r["code"] for r in rows}, key=lambda c: (c[0], int(c[1:]))):
        mine = [r for r in rows if r["code"] == code]
        good = sum(r.get("named", r.get("counted")) for r in mine)
        lines.append(f"  {code:<6}{good} of {len(mine)} right")
    return "\n".join(lines)


def best_settings(samples):
    """samples: (matched the right person, score, second score). Fewest wrong names first, then most right ones."""
    best = None
    data = np.array(samples, float)
    for threshold in np.arange(0.30, 0.6001, 0.01):
        for lead in (0.03, 0.05, 0.08, 0.10):
            passed = (data[:, 1] >= threshold) & (data[:, 1] - data[:, 2] >= lead)
            right, wrong = int((passed & (data[:, 0] == 1)).sum()), int((passed & (data[:, 0] == 0)).sum())
            choice = (-wrong, right, threshold, round(float(threshold), 3), lead)
            best = max(best, choice) if best else choice
    return {"threshold": best[3], "lead": best[4], "right": best[1], "wrong": -best[0], "faces": len(samples)}


def ask_people(groups, question):
    while True:
        text = input(question).strip()
        if not text:
            return None
        try:
            return read_codes(text, groups)
        except ValueError as error:
            print(error)


def main():
    options = argparse.ArgumentParser(prog="facedemo.check", description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("command", choices=("codes", "calibrate", "test", "report"))
    options.add_argument("--data", type=Path, default=DATA)
    options = options.parse_args()
    folder, results = options.data, options.data / "test-results.jsonl"
    if not (folder / "face-demo.db").exists():
        sys.exit("Add known people in the app first.")
    store = Store(folder / "face-demo.db")
    groups, names = store.groups(), store.shown_names()
    store.close()

    if options.command == "codes":
        for person_id, name in names.items():
            print(f"P{person_id}  {name}")
        return
    if options.command == "report":
        if not results.exists():
            sys.exit("No test has been run yet.")
        print(report([json.loads(line) for line in results.read_text("utf-8").splitlines()]))
        return

    engine, tuning = Engine(), Tuning.load(folder)
    ask_for_full_speed()
    if options.command == "test":
        print("Type who will appear, for example: P4, U1-girl. Press Enter alone to finish.\n"
              "Unknown people should stay in view for at least 6 seconds.")
        while people := ask_people(groups, "\nWho will appear? "):
            def wait(session):
                input("Camera on. Let them appear, then press Enter when they have left. ")
            try:
                trial = run_trial(engine, folder, tuning, people, wait)
            except RuntimeError as error:
                print(f"Not recorded: {error}")
                continue
            for row in trial["people"]:
                print(f"  {row['code']}: {'right' if row.get('named', row.get('counted')) else 'WRONG'}")
            if trial["wrong_names"]:
                print(f"  Wrong names shown: {trial['wrong_names']}")
            if input("Keep this result? (y/n) ").strip().lower().startswith("y"):
                trial["at"] = datetime.now().isoformat(timespec="seconds")
                with results.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(trial) + "\n")
        return

    print("One person at a time. Include known and unknown volunteers. Only match scores are used;\n"
          "no pictures are kept. Use different appearances for the final test. Press Enter alone to finish.")
    samples, seen = [], {"known": set(), "unknown": set()}
    while people := ask_people(groups, "\nWho is in front of the camera? "):
        if len(people) != 1:
            print("Use one person at a time.")
            continue
        code, kind, person_id, _ = people[0]

        def wait(session):
            session.watch.on_scores = lambda best, score, second, width: (
                samples.append((best == person_id, score, second)) if width >= tuning.min_face else None)
            input("Camera on. Let them move and turn a little for 10 seconds, then press Enter. ")
        try:
            run_trial(engine, folder, tuning, people, wait)
            seen[kind].add(code)
        except RuntimeError as error:
            print(error)
    if len(seen["known"]) < 2 or len(seen["unknown"]) < 1:
        sys.exit("Settings not changed. Calibration needs at least 2 known people and 1 unknown person.")
    found = best_settings(samples)
    print(f"\nSuggested: threshold {found['threshold']}, lead {found['lead']}. "
          f"Of {found['faces']} faces, {found['right']} were named correctly and {found['wrong']} wrongly.")
    if input("Use these settings in the app? (y/n) ").strip().lower().startswith("y"):
        tuning.threshold, tuning.lead = found["threshold"], found["lead"]
        tuning.save(folder)
        print("Saved. Restart the app to use them.")


if __name__ == "__main__":
    main()
