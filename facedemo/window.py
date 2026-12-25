"""The app window: Live, People and History."""
import gc
import io
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

from .enrol import check_person, save_person
from .session import Session, log_error
from .settings import COUNT_GROUPS, GROUP_NAMES, GROUPS, MAX_PHOTOS, MIN_PHOTOS
from .watch import CHECKING, UNKNOWN

FONT = "Segoe UI"
RED, GREEN, ORANGE, GREY = "#B3261E", "#1E8E3E", "#E37400", "#5F6368"
BANNER_TIME = 3.0  # seconds each alert message stays when others are waiting
PAGE = 200


def day_and_time(text):
    return datetime.fromisoformat(text).strftime("%d %b %Y  %H:%M:%S") if text else "Not recorded"


def picture_from(data, size):
    if not data:
        return None
    photo = Image.open(io.BytesIO(data))
    photo.thumbnail((size, size))
    if max(photo.size) < size:
        scale = size / max(photo.size)
        photo = photo.resize((round(photo.width * scale), round(photo.height * scale)))
    return ImageTk.PhotoImage(photo)


class LiveScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.session = None
        self.alert_until = 0
        self.photo = None
        self.drawn = 0
        self.problem_until = 0

        self.banner = tk.Label(self, text="", font=(FONT, 18, "bold"), anchor="w", padx=14, pady=8)
        self.banner.pack(fill="x")
        self.plain = self.banner.cget("background")
        self.canvas = tk.Canvas(self, background="#202124", highlightthickness=0, width=960, height=540)
        self.trouble = tk.Label(self, text="", font=(FONT, 11), foreground=RED, anchor="w")
        self.totals = ttk.Label(self, font=(FONT, 13))
        note = ttk.Label(self, text="Totals are visits, not different people, and may include estimates.", foreground=GREY)
        row = ttk.Frame(self)
        # The video is placed last, so on a small screen it shrinks and the buttons stay visible.
        row.pack(side="bottom", fill="x", pady=(8, 0))
        note.pack(side="bottom", fill="x")
        self.totals.pack(side="bottom", fill="x", pady=(2, 0))
        self.trouble.pack(side="bottom", fill="x")
        self.canvas.pack(fill="both", expand=True, pady=8)
        self.start_button = ttk.Button(row, text="Start", command=self.start)
        self.stop_button = ttk.Button(row, text="Stop", command=self.stop, state="disabled")
        self.start_button.pack(side="left")
        self.stop_button.pack(side="left", padx=8)
        self.message("Press Start to begin watching.")
        self.show_totals()

    def message(self, text):
        self.canvas.delete("all")
        self.canvas.create_text(max(self.canvas.winfo_width(), 960) / 2, max(self.canvas.winfo_height(), 540) / 2,
                                text=text, fill="white", font=(FONT, 16), width=800)

    def start(self):
        if self.session:
            return
        if not self.app.store.people():
            self.trouble["text"] = "No known people have been added yet. Everyone will show as Unknown."
            self.problem_until = time.monotonic() + 8
        self.session = Session(self.app.engine, self.app.store, self.app.tuning, self.app.open_source)
        self.session.start()
        self.message("Starting the camera...")
        self.start_button["state"], self.stop_button["state"] = "disabled", "normal"

    def stop(self):
        if not self.session:
            return
        session, self.session = self.session, None
        self.app.sound.set(False)
        session.stop()
        self.banner.configure(text="", background=self.plain)
        self.trouble["text"] = ""
        self.alert_until = 0
        self.message("Stopped. Press Start to begin watching.")
        self.start_button["state"], self.stop_button["state"] = "normal", "disabled"
        self.show_totals()

    def show_totals(self):
        totals = self.app.store.totals(datetime.now().date())
        self.totals["text"] = "Today:   " + "    ".join(f"{GROUP_NAMES[g]} {totals.get(g, 0)}" for g in COUNT_GROUPS)

    def refresh(self):
        """Called about 30 times a second while watching."""
        session, tick = self.session, time.monotonic()
        if session is None:
            return
        self.app.sound.set(session.sound_on())
        self.show_alert(tick)
        trouble = session.trouble()
        if trouble:
            self.message(trouble)  # never leave an old picture on the screen
            self.trouble["text"], self.problem_until = trouble, tick + 1
        else:
            self.draw(session)
        while not session.problems.empty():
            self.trouble["text"], self.problem_until = session.problems.get(), tick + 10
        if self.app.sound.failed:
            self.trouble["text"], self.problem_until = "The alert sound could not be played.", tick + 1
        if tick > self.problem_until:
            self.trouble["text"] = ""

    def show_alert(self, tick):
        """Each message gets its turn, so none is skipped."""
        if tick < self.alert_until:
            return
        try:
            alert = self.session.alerts.get_nowait()
        except queue.Empty:
            if tick > self.alert_until + BANNER_TIME and not self.session.sound_on():
                self.banner.configure(text="", background=self.plain)
            return
        self.banner.configure(text=f"ALERT: {alert.name} is here      {alert.now:%H:%M:%S}",
                              background=RED, foreground="white")
        self.alert_until = tick + BANNER_TIME

    def draw(self, session):
        newest = session.camera.newest
        if newest is None or newest[0] == self.drawn and self.canvas.find_withtag("video"):
            return
        self.drawn, picture = newest[0], newest[1]
        width, height = max(self.canvas.winfo_width(), 10), max(self.canvas.winfo_height(), 10)
        scale = min(width / picture.shape[1], height / picture.shape[0])
        size = max(1, int(picture.shape[1] * scale)), max(1, int(picture.shape[0] * scale))
        left, top = (width - size[0]) / 2, (height - size[1]) / 2
        small = cv2.cvtColor(cv2.resize(picture, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(Image.fromarray(small))
        self.canvas.delete("all")
        self.canvas.create_image(left, top, image=self.photo, anchor="nw", tags="video")
        for label in session.labels:
            x, y, w, h = (v * scale for v in label.box)
            x, y = x + left, y + top
            colour = {UNKNOWN: ORANGE, CHECKING: GREY}.get(label.who, GREEN)
            self.canvas.create_rectangle(x, y, x + w, y + h, outline=colour, width=3)
            # Windows draws this text itself, so names in any script look right.
            name = self.canvas.create_text(x + w / 2, max(y - 6, top + 26), text=label.text, fill="white",
                                           font=(FONT, 14, "bold"), anchor="s")
            x0, y0, x1, y1 = self.canvas.bbox(name)
            self.canvas.tag_lower(self.canvas.create_rectangle(x0 - 6, y0 - 2, x1 + 6, y1 + 2, fill=colour, outline=""), name)


class AddPerson(tk.Toplevel):
    def __init__(self, app, done):
        super().__init__(app.root)
        self.app, self.done, self.paths, self.busy = app, done, [], False
        self.title("Add a person")
        self.resizable(False, False)
        self.transient(app.root)
        box = ttk.Frame(self, padding=16)
        box.pack()
        self.name, self.group, self.agreed = tk.StringVar(), tk.StringVar(), tk.BooleanVar()
        ttk.Label(box, text="Name").grid(row=0, column=0, sticky="w", pady=6)
        entry = ttk.Entry(box, textvariable=self.name, width=36, font=(FONT, 11))
        entry.grid(row=0, column=1, sticky="w")
        ttk.Label(box, text="Group").grid(row=1, column=0, sticky="w", pady=6)
        groups = ttk.Frame(box)
        groups.grid(row=1, column=1, sticky="w")
        for group in GROUPS:
            ttk.Radiobutton(groups, text=GROUP_NAMES[group], value=group, variable=self.group).pack(side="left", padx=(0, 10))
        ttk.Label(box, text="Boy and girl are for children under 13.", foreground=GREY).grid(row=2, column=1, sticky="w")
        ttk.Label(box, text="Photos").grid(row=3, column=0, sticky="nw", pady=10)
        photos = ttk.Frame(box)
        photos.grid(row=3, column=1, sticky="w", pady=6)
        ttk.Button(photos, text="Choose photos...", command=self.choose).pack(anchor="w")
        self.chosen = ttk.Label(photos, text=f"Choose {MIN_PHOTOS} to {MAX_PHOTOS} clear photos of this person alone.",
                                foreground=GREY, wraplength=380)
        self.chosen.pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(box, variable=self.agreed, text=(
            "This person agreed to be added, or a parent or guardian agreed for a child.\n"
            "They know that their picture, name, date, and arrival and leaving times\n"
            "are kept until deleted, and that they can ask to be removed.")).grid(row=4, column=0, columnspan=2, sticky="w", pady=8)
        self.result = tk.Label(box, text="", foreground=RED, justify="left", wraplength=460, anchor="w")
        self.result.grid(row=5, column=0, columnspan=2, sticky="w")
        row = ttk.Frame(box)
        row.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        self.save_button = ttk.Button(row, text="Save", command=self.save)
        self.save_button.pack(side="left", padx=8)
        ttk.Button(row, text="Cancel", command=self.destroy).pack(side="left")
        entry.focus_set()

    def choose(self):
        paths = filedialog.askopenfilenames(parent=self, title="Choose photos",
                                            filetypes=[("Photos", "*.jpg *.jpeg *.png"), ("All files", "*.*")])
        if paths:
            self.paths = list(paths)
            self.chosen["text"] = f"{len(paths)} chosen: " + ", ".join(p.replace("\\", "/").rsplit("/", 1)[-1] for p in paths)

    def missing(self):
        if not self.name.get().strip():
            return "Enter a name."
        if not self.group.get():
            return "Choose a group."
        if not MIN_PHOTOS <= len(self.paths) <= MAX_PHOTOS:
            return f"Choose {MIN_PHOTOS} to {MAX_PHOTOS} photos."
        if not self.agreed.get():
            return "Confirm that this person, or a parent or guardian, agreed."
        return None

    def save(self):
        problem = self.missing()
        self.result["text"] = problem or "Checking the photos..."
        if problem or self.busy:
            return
        self.busy = True
        self.save_button["state"] = "disabled"
        details, answer = (self.name.get(), self.group.get()), queue.Queue()

        def check():
            try:
                answer.put(check_person(self.app.engine, self.app.store, self.app.tuning, details[0], self.paths))
            except Exception as error:
                log_error("add person", error)
                answer.put(None)

        threading.Thread(target=check, daemon=True).start()
        self.after(50, self.wait, answer, details)

    def wait(self, answer, details):
        if answer.empty():
            self.after(50, self.wait, answer, details)
            return
        check = answer.get()
        self.busy = False
        self.save_button["state"] = "normal"
        if check is None:
            self.result["text"] = "The photos could not be checked. Nothing was saved."
        elif check.problems:
            self.result["text"] = "\n".join(check.problems)
        else:
            self.result["text"] = ""
            if check.warnings and not messagebox.askyesno(
                    "Check before saving", "\n\n".join(check.warnings) + "\n\nSave this person anyway?",
                    icon="warning", default="no", parent=self):
                return
            try:
                self.app.change_people(lambda: save_person(self.app.store, *details, check, datetime.now().astimezone()))
            except ValueError as error:
                self.result["text"] = str(error)
                return
            except Exception as error:
                log_error("save person", error)
                self.result["text"] = "This person could not be saved. Check the free disk space."
                return
            self.destroy()
            self.done()


class PeopleScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.heading = ttk.Label(self, font=(FONT, 13))
        self.heading.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(self)
        row.pack(fill="x", side="bottom", pady=(8, 0))
        ttk.Button(row, text="Add a person...", command=lambda: AddPerson(app, self.refresh)).pack(side="left")
        ttk.Label(row, text="Change group to").pack(side="left", padx=(24, 6))
        self.group = ttk.Combobox(row, values=[GROUP_NAMES[g] for g in GROUPS], state="readonly", width=9)
        self.group.pack(side="left")
        ttk.Button(row, text="Change", command=self.change).pack(side="left", padx=6)
        ttk.Button(row, text="Remove...", command=self.remove).pack(side="right")
        columns = {"name": ("Name", 280), "group": ("Group", 100), "photos": ("Photos", 80), "agreed": ("Agreed on", 140)}
        self.table = ttk.Treeview(self, columns=list(columns), show="headings", selectmode="browse")
        for key, (title, width) in columns.items():
            self.table.heading(key, text=title, anchor="w")
            self.table.column(key, width=width, anchor="w")
        self.table.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        self.table.delete(*self.table.get_children())
        people, shown = self.app.store.people(), self.app.store.shown_names()
        for person_id, _, group, agreed, photos in people:
            self.table.insert("", "end", iid=str(person_id), values=(shown[person_id], GROUP_NAMES[group], photos, agreed))
        self.heading["text"] = f"Known people: {len(people)} of 50"

    def selected(self):
        chosen = self.table.selection()
        if not chosen:
            messagebox.showinfo("Choose a person", "Select a person in the list first.", parent=self)
            return None
        return int(chosen[0])

    def change(self):
        person_id = self.selected()
        if person_id is None or self.group.current() < 0:
            return
        self.app.change_people(lambda: self.app.store.change_group(person_id, GROUPS[self.group.current()]))
        self.refresh()

    def remove(self):
        person_id = self.selected()
        if person_id is None:
            return
        name, visits = self.app.store.shown_names()[person_id], self.app.store.visit_count(person_id)
        if messagebox.askyesno("Remove this person?", (
                f"This permanently deletes {name}, their photos and face data, and {visits} saved visit(s) with pictures.\n\n"
                "It cannot be undone. Daily totals do not change.\n\nRemove them?"), icon="warning", default="no", parent=self):
            self.app.change_people(lambda: self.app.store.remove_person(person_id))
            self.refresh()
            messagebox.showinfo("Removed", "Remember to delete the original photos and any backups too.", parent=self)


class HistoryScreen(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app, self.pictures, self.people = app, [], {}
        ttk.Label(self, text="Visits by known people", font=(FONT, 13)).grid(row=0, column=0, sticky="w")
        columns = {"name": ("Name", 200), "arrived": ("Arrived", 170), "left": ("Left", 170)}
        self.table = ttk.Treeview(self, columns=list(columns), show="headings", selectmode="browse", height=14)
        for key, (title, width) in columns.items():
            self.table.heading(key, text=title, anchor="w")
            self.table.column(key, width=width, anchor="w")
        self.table.grid(row=1, column=0, sticky="nsew", pady=6)
        bar = ttk.Scrollbar(self, command=self.table.yview)
        bar.grid(row=1, column=1, sticky="ns", pady=6)
        self.table["yscrollcommand"] = bar.set
        self.table.bind("<<TreeviewSelect>>", lambda _: self.show())
        side = ttk.Frame(self, padding=(16, 0))
        side.grid(row=1, column=2, sticky="n")
        self.views = []
        for i, title in enumerate(("Saved at this visit", "Photo when added")):
            ttk.Label(side, text=title).grid(row=0, column=i, padx=8, sticky="w")
            holder = tk.Label(side, background="#E8EAED")
            holder.grid(row=1, column=i, padx=8, pady=4)
            self.views.append(holder)
        self.blank = ImageTk.PhotoImage(Image.new("RGB", (190, 190), "#E8EAED"))
        ttk.Label(side, text="If these are different people, delete the visit.", foreground=GREY).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=8)
        row = ttk.Frame(self)
        row.grid(row=2, column=0, columnspan=3, sticky="ew")
        self.more = ttk.Button(row, text="Show older", command=self.older)
        self.more.pack(side="left")
        ttk.Button(row, text="Delete this visit...", command=self.delete).pack(side="left", padx=8)
        ttk.Label(self, text="Daily totals (visits, may include estimates)", font=(FONT, 13)).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(14, 4))
        self.days = ttk.Treeview(self, columns=("day",) + COUNT_GROUPS, show="headings", height=6)
        self.days.heading("day", text="Day", anchor="w")
        self.days.column("day", width=130)
        for group in COUNT_GROUPS:
            self.days.heading(group, text=GROUP_NAMES[group], anchor="w")
            self.days.column(group, width=90)
        self.days.grid(row=4, column=0, columnspan=3, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.refresh()

    def refresh(self):
        self.table.delete(*self.table.get_children())
        self.people = {}
        self.names = self.app.store.shown_names()
        self.older()
        self.days.delete(*self.days.get_children())
        for day, totals in self.app.store.all_totals():
            self.days.insert("", "end", values=(day, *(totals.get(g, 0) for g in COUNT_GROUPS)))
        self.show()

    def older(self):
        rows = self.app.store.visits(PAGE, min(self.people) if self.people else None)
        for visit_id, person_id, arrived, left in rows:
            self.people[visit_id] = person_id
            self.table.insert("", "end", iid=str(visit_id), values=(
                self.names.get(person_id, "?"), day_and_time(arrived), day_and_time(left)))
        self.more["state"] = "normal" if len(rows) == PAGE else "disabled"

    def show(self):
        chosen = self.table.selection()
        found = [None, None]
        if chosen:
            visit_id = int(chosen[0])
            found = [picture_from(self.app.store.visit_picture(visit_id), 190),
                     picture_from(self.app.store.first_photo(self.people[visit_id]), 190)]
        self.pictures = [p or self.blank for p in found]
        for holder, picture in zip(self.views, self.pictures):
            holder["image"] = picture

    def delete(self):
        chosen = self.table.selection()
        if not chosen:
            messagebox.showinfo("Choose a visit", "Select a visit in the list first.", parent=self)
            return
        name, arrived, _ = self.table.item(chosen[0], "values")
        if messagebox.askyesno("Delete this visit?", (
                f"This permanently deletes the saved picture and times for {name}, arrived {arrived}.\n\n"
                "It cannot be undone. Daily totals do not change.\n\nDelete it?"), icon="warning", default="no", parent=self):
            self.app.store.delete_visit(int(chosen[0]))
            self.refresh()


class App:
    def __init__(self, root, engine, store, tuning, sound, open_source=None):
        self.root, self.engine, self.store, self.tuning, self.sound = root, engine, store, tuning, sound
        self.open_source = open_source
        root.title("Face Recognition Security Demo")
        width, height = min(1040, root.winfo_screenwidth() - 40), min(800, root.winfo_screenheight() - 110)
        root.geometry(f"{width}x{height}+20+10")
        root.minsize(min(860, width), min(560, height))
        root.report_callback_exception = self.unexpected
        ttk.Style(root).configure("Treeview", rowheight=26, font=(FONT, 10))
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True)
        self.live, self.people, self.history = (s(self.tabs, self) for s in (LiveScreen, PeopleScreen, HistoryScreen))
        for screen, title in ((self.live, "  Live  "), (self.people, "  People  "), (self.history, "  History  ")):
            self.tabs.add(screen, text=title)
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.changed())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.next_totals = 0
        self.closed = False
        # Window parts must be cleaned up by this thread. Automatic clean-up could run in
        # a background thread and crash the app, so do it here instead.
        gc.disable()
        self.next_cleanup = 0
        self.loop()

    def changed(self):
        screen = self.tabs.nametowidget(self.tabs.select())
        if screen is not self.live:
            screen.refresh()

    def change_people(self, change):
        """Hold recognition while the known list changes."""
        if self.live.session:
            with self.live.session.paused():
                change()
        else:
            change()

    def loop(self):
        if self.closed:
            return
        try:
            self.live.refresh()
            if self.live.session and time.monotonic() > self.next_totals:
                self.live.show_totals()
                self.next_totals = time.monotonic() + 1
            if time.monotonic() > self.next_cleanup:
                gc.collect()
                self.next_cleanup = time.monotonic() + 10
        except Exception as error:
            log_error("window", error)
        self.root.after(33, self.loop)

    def unexpected(self, kind, error, trace):
        log_error("window", error)
        messagebox.showerror("Something went wrong", "That did not work. Please try again.", parent=self.root)

    def close(self):
        self.closed = True
        self.live.stop()
        self.sound.set(False)
        self.root.destroy()
