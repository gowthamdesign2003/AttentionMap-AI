"""Edit existing voice takes to the IOES camera timeline and write optional captions."""

import json
import subprocess
import sys
import textwrap
import wave
from pathlib import Path

import numpy as np

ff = "node_modules/@ffmpeg-installer/darwin-arm64/ffmpeg"
work = Path("work")
cut = "launch" if "--launch" in sys.argv else "ioes"
export = "AttentionMap-AI-Launch" if cut == "launch" else "AttentionMap-AI-IOES"
rate = 48000
duration = json.loads(Path(f"{cut}-edit.json").read_text())[-1][1]
mix = np.zeros((duration * rate, 2), dtype="<i2")
captions = []


def stamp(t):
    m, ms = divmod(round(t * 1000), 60000)
    return f"00:{m:02}:{ms // 1000:02},{ms % 1000:03}"


# Normalize the whole performance once so short phrases retain their dynamics.
tracks = json.loads(Path(f"{cut}-voice.json").read_text())
(path,) = work.glob(tracks["file"] + ".wav")
data = subprocess.check_output(
    [
        ff, "-v", "error", "-i", str(path),
        "-af", "highpass=f=65,loudnorm=I=-16:TP=-2:LRA=7",
        "-ar", str(rate), "-ac", "2", "-f", "s16le", "-",
    ]
)
take = np.frombuffer(data, dtype="<i2").reshape(-1, 2)
previous = 0
for at, start, stop in tracks["edits"]:
    samples = take[round(start * rate) : round(stop * rate)].copy()
    assert abs(len(samples) / rate - (stop - start)) < 0.04
    fade = np.linspace(0, 1, 720)[:, None]
    samples[:720] = samples[:720] * fade
    samples[-720:] = samples[-720:] * fade[::-1]
    offset = round(at * rate)
    assert offset >= previous
    previous = offset + len(samples)
    mix[offset:previous] = samples
previous = 0
for a, b, text in tracks["captions"]:
    assert previous <= a < b <= duration, text
    previous = b
    timing = f"{stamp(a)} --> {stamp(b)}"
    captions.append(f"{len(captions) + 1}\n{timing}\n{textwrap.fill(text, 45)}\n")
with wave.open(f"work/{cut}-mix.wav", "wb") as wav:
    wav.setparams((2, 2, rate, len(mix), "NONE", ""))
    wav.writeframes(mix.tobytes())
Path(f"exports/{export}.en.srt").write_text("\n".join(captions))
if "--listen" in sys.argv:
    sys.exit(0)
subprocess.run(
    [
        ff,
        "-y",
        "-v",
        "error",
        "-i",
        f"work/{cut}-silent.mp4",
        "-i",
        f"work/{cut}-mix.wav",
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
        f"exports/{export}.mp4",
    ],
    check=True,
)
