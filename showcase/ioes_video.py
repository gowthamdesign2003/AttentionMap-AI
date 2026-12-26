"""Conform the recorded frames and pointer path to Remotion's edit clock."""

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(2)
work = Path("work")
plan = json.loads((work / "ioes-plan.json").read_text())
ff = "node_modules/@ffmpeg-installer/darwin-arm64/ffmpeg"
pointer = np.array(
    [[0, 0], [2, 29], [10, 22], [16, 34], [21, 31], [15, 20], [25, 20]], np.int32
)


def frames(indices):
    last = None
    rendered = None
    for n in indices:
        name, z, left, top, x, y = plan[n]
        state = (name, round(z, 6), round(left, 3), round(top, 3), round(x), round(y))
        if state != last:
            if last is None or name != last[0]:
                src = cv2.imread(str(work / "final" / name))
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
        yield n, rendered


if "--check" in sys.argv:
    grid = np.full((7 * 190, 4 * 338, 3), 255, np.uint8)
    for i, (n, img) in enumerate(
        frames(
            [
                int(x * 30)
                for x in [
                    3,
                    8,
                    12,
                    20,
                    26,
                    33,
                    40,
                    48,
                    52,
                    57,
                    65,
                    72,
                    77,
                    82,
                    88,
                    94,
                    100,
                    110,
                    116,
                    121,
                    130,
                    142,
                    153,
                    158,
                    166,
                    177,
                    184,
                    189,
                ]
            ]
        )
    ):
        y, x = divmod(i, 4)
        grid[y * 190 : y * 190 + 189, x * 338 : x * 338 + 336] = cv2.resize(
            img, (336, 189), interpolation=cv2.INTER_AREA
        )
    cv2.imwrite("work/ioes-proof.jpg", grid)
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
        "work/ioes-silent.mp4",
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for n, image in frames(range(len(plan))):
            if n % 300 == 0:
                print(n, flush=True)
            proc.stdin.write(memoryview(image))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed")
