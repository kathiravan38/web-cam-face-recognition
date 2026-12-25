"""Start the app: python -m facedemo"""
import argparse
import ctypes
import logging
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from .engine import Engine, ModelError, ask_for_full_speed
from .session import log_error
from .settings import DATA, Tuning
from .sound import AlertSound
from .store import Store, StoreError
from .window import App


def main():
    options = argparse.ArgumentParser(prog="facedemo")
    options.add_argument("--data", type=Path, default=DATA, help="folder for saved data")
    folder = options.parse_args().data

    root = tk.Tk()
    root.withdraw()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    running = kernel.CreateMutexW(None, False, "FaceRecognitionSecurityDemo")
    if ctypes.get_last_error() == 183:
        messagebox.showinfo("Already open", "The app is already open.")
        return
    try:
        folder.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=folder / "errors.log", level=logging.ERROR, format="%(asctime)s %(message)s")
        store = Store(folder / "face-demo.db")
        engine = Engine()
        tuning = Tuning.load(folder)
        sound = AlertSound(folder)
    except (StoreError, ModelError) as error:
        messagebox.showerror("The app cannot start", str(error))
        return
    except Exception as error:
        log_error("start", error)
        messagebox.showerror("The app cannot start", "The app could not start. Check the free disk space.")
        return
    ask_for_full_speed()
    if shutil.disk_usage(folder).free < 1_000_000_000:
        messagebox.showwarning("Low disk space", "Less than 1 GB is free. New pictures may not be saved.")
    app = App(root, engine, store, tuning, sound)
    root.deiconify()
    root.mainloop()
    store.close()
    del app, running


if __name__ == "__main__":
    main()
