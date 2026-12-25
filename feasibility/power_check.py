"""Does Windows' power saving slow this program down? Switches it off and on for this program only."""
import ctypes
import time
from ctypes import wintypes

import cv2
import numpy as np

import fair_speed as f

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.GetCurrentProcess.restype = wintypes.HANDLE
kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]


class Throttling(ctypes.Structure):
    _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]


def full_speed(on):
    """on: ask Windows for full speed. off: let Windows decide, which is the normal behaviour."""
    state = Throttling(1, 1 if on else 0, 0)
    if not kernel.SetProcessInformation(kernel.GetCurrentProcess(), 4, ctypes.byref(state), ctypes.sizeof(state)):
        raise ctypes.WinError(ctypes.get_last_error())


if __name__ == "__main__":
    cv2.setNumThreads(1)
    run = f.OPTIONS["D all ONNX Runtime, 640"]
    run()
    begin = time.perf_counter()
    for part in range(8):
        on = part % 2 == 1
        full_speed(on)
        times, end = [], time.perf_counter() + 7
        while time.perf_counter() < end:
            start = time.perf_counter()
            times.append(f.timed(run))
            time.sleep(max(0, 1 / 8 - (time.perf_counter() - start)))
        f.show(f"{time.perf_counter() - begin:3.0f}s full speed asked={on}", times)
    full_speed(False)
