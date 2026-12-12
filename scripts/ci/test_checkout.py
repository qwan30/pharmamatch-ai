import hashlib
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[2]
entries = (root / "scripts/ci/original-inputs.sha256").read_text(encoding="utf-8").splitlines()
paths = dict(entry.split("  ", 1)[::-1] for entry in entries)
assert len(paths) == 4 and len(entries) == 4
with TemporaryDirectory() as directory:
    temp = Path(directory)
    env = dict(os.environ, GIT_INDEX_FILE=str(temp / "index"))
    for mode in ("true", "false"):
        dest = temp / mode
        dest.mkdir()
        git = ["git", "-c", "core.autocrlf=" + mode, "-c", "core.longpaths=true"]
        subprocess.run(git + ["read-tree", "HEAD"], cwd=root, env=env, check=True)
        subprocess.run(git + ["add", ".gitattributes"], cwd=root, env=env, check=True)
        subprocess.run(git + ["checkout-index", "--prefix=" + dest.as_posix() + "/", ".gitattributes", *paths], cwd=root, env=env, check=True)
        for path, expected in paths.items():
            assert hashlib.sha256((dest / path).read_bytes()).hexdigest() == expected, path
        print("All four checksums match in a fresh checkout with core.autocrlf=" + mode)
