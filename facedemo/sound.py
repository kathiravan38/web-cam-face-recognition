"""The alert sound. Windows repeats it without a gap until it is stopped."""
import math
import struct
import wave
import winsound

RATE = 22050


def make_sound(path):
    """Two tones, half a second each, fading at the edges so that they do not click."""
    samples = []
    for tone in (880, 1175):
        length = RATE // 2
        for i in range(length):
            fade = min(1, i / 300, (length - i) / 300)
            samples.append(int(16000 * fade * math.sin(2 * math.pi * tone * i / RATE)))
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(struct.pack(f"<{len(samples)}h", *samples))


class AlertSound:
    def __init__(self, folder, play=winsound.PlaySound):
        self._path = str(folder / "alert.wav")
        self._play = play
        self.on = False
        self.failed = False
        make_sound(self._path)

    def set(self, on):
        if on == self.on:
            return
        self.on = on
        try:
            if on:
                self._play(self._path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT)
            else:
                self._play(None, 0)
            self.failed = False
        except RuntimeError:
            self.failed = True
