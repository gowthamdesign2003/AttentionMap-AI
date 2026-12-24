"""Install a verified upstream SearXNG tarball outside the application environment."""

import hashlib
import shutil
import subprocess
import tarfile
from pathlib import Path

commit = "83df62b08fba75f8bc54de31e44a105291cbd125"
digest = "c4ba14fb953c2bebf4510afe2ad4c8ef00c6287251be435799f72943f4170a18"
data = Path(__file__).resolve().parents[1] / "data"
data.mkdir(exist_ok=True)
archive = data / "searx.tar.gz"
source = data / "searxng"
env = data / "search-env"
uv = shutil.which("uv") or str(data.parent / ".bootstrap/bin/uv")
if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
    subprocess.run(
        [
            "curl",
            "--retry",
            "2",
            "-fsSL",
            f"https://codeload.github.com/searxng/searxng/tar.gz/{commit}",
            "-o",
            str(archive),
        ],
        check=True,
    )
if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
    raise RuntimeError("SearXNG source checksum mismatch")
with tarfile.open(archive) as tar:
    for member in tar:
        member.name = member.name.partition("/")[2]
        if member.name:
            tar.extract(member, source, filter="data")
if not (env / "bin/python").exists():
    subprocess.run([uv, "venv", "--python", "3.12", str(env)], check=True)
subprocess.run(
    [
        uv,
        "pip",
        "install",
        "--python",
        str(env / "bin/python"),
        "-r",
        str(source / "requirements.txt"),
    ],
    check=True,
)
