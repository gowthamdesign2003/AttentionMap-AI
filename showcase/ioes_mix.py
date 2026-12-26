"""Edit existing voice takes to the IOES camera timeline and write optional captions."""

import json
import subprocess
import textwrap
import wave
from pathlib import Path

import numpy as np

ff = "node_modules/@ffmpeg-installer/darwin-arm64/ffmpeg"
work = Path("work")
rate = 48000
duration = json.loads(Path("ioes-edit.json").read_text())[-1][1]
mix = np.zeros((duration * rate, 2), dtype="<i2")
captions = []


def stamp(t):
    m, ms = divmod(round(t * 1000), 60000)
    return f"00:{m:02}:{ms // 1000:02},{ms % 1000:03}"


previous = 0
for at, name, start, stop, lines in json.loads(Path("ioes-voice.json").read_text()):
    (path,) = work.glob(name + ".wav")
    data = subprocess.check_output(
        [
            ff,
            "-v",
            "error",
            "-ss",
            str(start),
            "-t",
            str(stop - start),
            "-i",
            str(path),
            "-af",
            "highpass=f=65,loudnorm=I=-16:TP=-2:LRA=7",
            "-ar",
            str(rate),
            "-ac",
            "2",
            "-f",
            "s16le",
            "-",
        ]
    )
    samples = np.frombuffer(data, dtype="<i2").reshape(-1, 2).copy()
    assert abs(len(samples) / rate - (stop - start)) < 0.04
    fade = np.linspace(0, 1, 720)[:, None]
    samples[:720] = samples[:720] * fade
    samples[-720:] = samples[-720:] * fade[::-1]
    offset = round(at * rate)
    assert offset >= previous
    previous = offset + len(samples)
    mix[offset:previous] = samples
    for a, b, text in lines:
        assert start <= a < b <= stop, text
        timing = f"{stamp(at + a - start)} --> {stamp(at + b - start)}"
        captions.append(f"{len(captions) + 1}\n{timing}\n{textwrap.fill(text, 45)}\n")
with wave.open("work/ioes-mix.wav", "wb") as wav:
    wav.setparams((2, 2, rate, len(mix), "NONE", ""))
    wav.writeframes(mix.tobytes())
Path("exports/AttentionMap-AI-IOES.en.srt").write_text("\n".join(captions))
subprocess.run(
    [
        ff,
        "-y",
        "-v",
        "error",
        "-i",
        "work/ioes-silent.mp4",
        "-i",
        "work/ioes-mix.wav",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=AttentionMap AI | IOES walkthrough",
        "-metadata",
        "artist=Gowtham L.",
        "exports/AttentionMap-AI-IOES.mp4",
    ],
    check=True,
)
