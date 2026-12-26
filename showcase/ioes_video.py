"""Conform the recorded frames and pointer path to Remotion's edit clock."""

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(2)
work = Path("work")
cut = "launch" if "--launch" in sys.argv else "ioes"
plan = json.loads((work / f"{cut}-plan.json").read_text())
ff = "node_modules/@ffmpeg-installer/darwin-arm64/ffmpeg"
pointer = np.array(
    [[0, 0], [2, 29], [10, 22], [16, 34], [21, 31], [15, 20], [25, 20]], np.int32
)


def frames(indices):
    last = None
    rendered = None
    last_intro = None
    for n in indices:
        name, z, left, top, x, y = plan[n]
        state = (name, round(z, 6), round(left, 3), round(top, 3), round(x), round(y))
        if state != last:
            if last is None or name != last[0]:
                src = cv2.imread(str(work / "final" / name))
                if name.startswith("../intro/") and src.shape[:2] != (1080, 1920):
                    src = cv2.resize(src, (1920, 1080), interpolation=cv2.INTER_AREA)
                assert src.shape == (1080, 1920, 3)
            if z == 1:
                rendered = src.copy()
            else:
                transform = np.array([[z, 0, -left], [0, z, -top]], np.float32)
                rendered = cv2.warpAffine(
                    src, transform, (1920, 1080), borderMode=cv2.BORDER_REPLICATE
                )
            points = pointer + np.array(
                [round(x * z - left), round(y * z - top)], np.int32
            )
            cv2.polylines(rendered, [points], True, (255, 255, 255), 4, cv2.LINE_AA)
            cv2.fillPoly(rendered, [points], (31, 23, 22), cv2.LINE_AA)
            last = state
        if cut == "ioes" and n == 242:
            last_intro = rendered
        if 243 <= n < 249 and last_intro is not None:
            yield n, cv2.addWeighted(last_intro, (249-n)/7, rendered, (n-242)/7, 0)
        else:
            yield n, rendered


if "--check" in sys.argv:
    shots = json.loads(Path(f"{cut}-edit.json").read_text())
    indices = [round(30 * (a[1] * .25 + b[1] * .75)) for a, b in zip(shots, shots[1:])]
    grid = np.full((((len(indices) + 3) // 4) * 190, 4 * 338, 3), 255, np.uint8)
    for i, (n, img) in enumerate(frames(indices)):
        y, x = divmod(i, 4)
        grid[y * 190 : y * 190 + 189, x * 338 : x * 338 + 336] = cv2.resize(
            img, (336, 189), interpolation=cv2.INTER_AREA
        )
    cv2.imwrite(f"work/{cut}-proof.jpg", grid)
else:
    command = [
        ff,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "1920x1080",
        "-r",
        "30",
        "-i",
        "pipe:0",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-color_range",
        "tv",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-preset",
        "veryfast",
        "-threads",
        "4",
        f"work/{cut}-silent.mp4",
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for n, image in frames(range(len(plan))):
            if n % 300 == 0:
                print(n, flush=True)
            proc.stdin.write(memoryview(image))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed")
