"""Find out which processor settings stop the tools slowing each other down. 5 made-up faces."""
import itertools
import time

import cv2
import numpy as np
import onnxruntime as ort

import fair_speed as f
from full_speed import sface_bytes
from model_speed import YUNET


def quiet_session(model, threads, spin):
    o = ort.SessionOptions()
    o.log_severity_level = 3
    o.intra_op_num_threads = threads
    o.add_session_config_entry("session.intra_op.allow_spinning", "1" if spin else "0")
    return ort.InferenceSession(model, o, providers=["CPUExecutionProvider"])


if __name__ == "__main__":
    # Where does the time go with the settings used so far?
    parts = {"detect": f.detect_fast,
             "align 5": lambda: [f.aligner.alignCrop(f.picture, r) for r in f.rows],
             "whole": f.OPTIONS["D all ONNX Runtime, 640"]}
    for name, run in parts.items():
        run()
        f.show("before: " + name, [f.timed(run) for _ in range(15)])

    weights = sface_bytes()
    settings = list(itertools.product((True, False), (2, 4), (1, 4)))
    made = {s: (quiet_session(YUNET, s[1], s[0]), quiet_session(weights, s[1], s[0])) for s in settings}
    log = {s: [] for s in settings}
    for _ in range(5):
        for s in settings:
            f.fast_yunet, f.fast_sface = made[s]
            cv2.setNumThreads(s[2])
            parts["whole"]()
            log[s] += [f.timed(parts["whole"]) for _ in range(8)]
    for (spin, threads, cv), times in log.items():
        f.show(f"wait-busy={spin} ort={threads} cv={cv}", times)

    # Hold the best setting for 15 seconds, at 8 pictures a second like the real app.
    best = min(log, key=lambda s: np.median(log[s]))
    f.fast_yunet, f.fast_sface = made[best]
    cv2.setNumThreads(best[2])
    times, end = [], time.perf_counter() + 15
    while time.perf_counter() < end:
        start = time.perf_counter()
        times.append(f.timed(parts["whole"]))
        time.sleep(max(0, 1 / 8 - (time.perf_counter() - start)))
    f.show(f"best {best}, 8 a second", times)
