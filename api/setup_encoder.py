"""Install the exact local MiniLM assets validated by this project."""

import subprocess
from hashlib import sha256
from pathlib import Path

root = Path("models/encoder")
for line in Path("models/encoder.sha256").read_text().splitlines():
    expected, name = line.split()
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or sha256(path.read_bytes()).hexdigest() != expected:
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/{name}",
                "-o",
                str(path),
            ],
            check=True,
        )
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError(f"Invalid model asset: {name}")
