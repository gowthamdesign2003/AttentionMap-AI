"""Write the caption sidecar, check both streams and decode the complete exports."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path("exports")
ROOT.mkdir(exist_ok=True)
STEM = ROOT / "AttentionMap-AI"
FF = "node_modules/@ffmpeg-installer/darwin-arm64/ffmpeg"
FP = "node_modules/@ffprobe-installer/darwin-arm64/ffprobe"


def stamp(t):
    minutes, milliseconds = divmod(round(t * 1000), 60000)
    seconds, millis = divmod(milliseconds, 1000)
    return f"00:{minutes:02}:{seconds:02},{millis:03}"


def captions():
    rows = json.loads(Path("script.json").read_text())
    lines = []
    last = 0
    for index, (start, end, text) in enumerate(rows, 1):
        assert last <= start < end <= 86 and text.strip()
        last = end
        lines.append(f"{index}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    STEM.with_suffix(".en.srt").write_text("\n".join(lines))


def verify(name):
    video = f"{STEM}-{name}.mp4"
    info = json.loads(
        subprocess.check_output(
            [FP, "-v", "error", "-show_streams", "-show_format", "-of", "json", video]
        )
    )
    v, a = info["streams"]
    assert (v["width"], v["height"]) == {"Wide": (1920, 1080), "Social": (1080, 1350)}[
        name
    ]
    assert v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p"
    assert v["avg_frame_rate"] == "30/1" and int(v["nb_frames"]) == 2580
    assert (
        a["codec_name"] == "aac" and a["channels"] == 2 and a["sample_rate"] == "48000"
    )
    assert all(abs(float(s["duration"]) - 86) < 0.05 for s in (v, a, info["format"]))
    subprocess.run(
        [FF, "-xerror", "-v", "error", "-i", video, "-f", "null", "-"], check=True
    )
    print(
        video,
        v["width"],
        v["height"],
        v["nb_frames"],
        a["duration"],
        Path(video).stat().st_size,
        "bytes, decoded OK",
    )
    subprocess.run(
        [
            FF,
            "-v",
            "error",
            "-y",
            "-i",
            video,
            "-vf",
            "fps=1/5,scale=320:-2,tile=4x5",
            "-frames:v",
            "1",
            f"work/{name}-proof.jpg",
        ],
        check=True,
    )


captions()
for cut in sys.argv[1:]:
    verify(cut)
