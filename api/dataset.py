"""Read selected UEyes pairs via HTTP ranges, verifying ZIP CRC on extraction."""

import concurrent.futures
import pathlib
import subprocess
import sys
import zipfile

root = pathlib.Path("data")
url = "https://zenodo.org/records/8010312/files/UEyes_dataset.zip"
size = 12912746325


def fetch_segment(a, b):
    result = subprocess.run(
        [
            "curl",
            "-fsSL",
            "--retry",
            "4",
            "--retry-all-errors",
            "--max-time",
            "90",
            "--max-filesize",
            str(b - a),
            "-r",
            f"{a}-{b - 1}",
            url,
        ],
        check=True,
        capture_output=True,
    )
    if len(result.stdout) != b - a:
        raise ValueError("Incomplete range")
    return result.stdout


def fetch(bounds):
    a, b = bounds
    p = root / str(a)
    if not p.exists() or p.stat().st_size != b - a:
        if b - a > 5000000 and a != 12889539827:
            blocks = [
                fetch_segment(i, min(i + 2000000, b)) for i in range(a, b, 2000000)
            ]
            p.write_bytes(b"".join(blocks))
            return p
        subprocess.run(
            [
                "curl",
                "--retry",
                "4",
                "--retry-all-errors",
                "-fsSL",
                "--max-filesize",
                str(b - a),
                "-r",
                f"{a}-{b - 1}",
                url,
                "-o",
                str(p),
            ],
            check=True,
        )
        assert p.stat().st_size == b - a
    return p


def prepare(count):
    root.mkdir(exist_ok=True)
    archive = root / "ueyes.sparse"
    start = 12889539827
    with archive.open("wb") as f:
        f.seek(start)
        f.write(fetch((start, size)).read_bytes())
    with zipfile.ZipFile(archive) as z:
        paths = ["UEyes_dataset/images/", "UEyes_dataset/saliency_maps/heatmaps_3s/"]
        names = [
            n.split("/")[-1]
            for n in z.namelist()
            if n.startswith(paths[0]) and n.endswith(".png")
        ][:count]
        ranges = []
        for path in paths:
            entries = [z.getinfo(path + n) for n in names]
            a = min(i.header_offset for i in entries)
            b = max(i.header_offset + i.compress_size + 512 for i in entries)
            for j in range(a, b, 10000000):
                ranges.append((j, min(j + 10000000, b)))
        with concurrent.futures.ThreadPoolExecutor(5) as pool, archive.open("r+b") as f:
            for (a, b), p in zip(ranges, pool.map(fetch, ranges)):
                f.seek(a)
                f.write(p.read_bytes())
                print(a, flush=True)
        for path, folder in zip(paths, ["images", "maps"]):
            (root / folder).mkdir(exist_ok=True)
            for name in names:
                (root / folder / name).write_bytes(z.read(path + name))


if __name__ == "__main__":
    prepare(int(sys.argv[1]) if len(sys.argv) > 1 else 320)
