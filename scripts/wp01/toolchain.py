import hashlib
import os
import platform
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve

versions = {"golangci-lint": "2.16.0", "sqlc": "1.31.1"}
checksums = {
    "windows-amd64": {
        "sqlc": "352711fa7dcb05dcdfefca0ad71b2c9a74fd090f8d7fc609419de4cbc725429f",
        "golangci-lint": "56481aba18cd0c47d93598c85e369090375e83c0ee1da0b4e08f381d6cec8219",
    },
    "linux-amd64": {
        "sqlc": "497ae4fcdfa64c5b0c311ffe4c2bd991e43991e82e5367792ed78bc2dca27354",
        "golangci-lint": "9bb2f6f4a1d527a30f4dbf185efcb6435e86578f3bef62eb0a476467ca15e758",
    },
    "darwin-arm64": {
        "sqlc": "21602158c99eb1f2bae197a66abfb1941d1e9e50b23125bb193349c6b1acc71e",
        "golangci-lint": "8f3104e0d219eab74e020263cc3b7a19f5b8868bbf4778ccce2eaaa86bfe5bcf",
    },
}


def tool(name):
    version = versions[name]
    platform_id = (
        platform.system().lower()
        + "-"
        + {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64"}[
            platform.machine().lower()
        ]
    )
    dest = (
        Path(__file__).resolve().parents[2]
        / ".local/tools"
        / version
        / (name + (".exe" if os.name == "nt" else ""))
    )
    for candidate in (shutil.which(name), str(dest) if dest.exists() else None):
        if candidate and version in subprocess.check_output(
            [candidate, "version"], text=True
        ):
            return candidate
    ext = "zip" if os.name == "nt" else "tar.gz"
    repo = "sqlc-dev/sqlc" if name == "sqlc" else "golangci/golangci-lint"
    prefix = (
        f"sqlc_{version}_{platform_id.replace('-', '_')}"
        if name == "sqlc"
        else f"golangci-lint-{version}-{platform_id}"
    )
    src = f"https://github.com/{repo}/releases/download/v{version}/{prefix}.{ext}"
    path = dest.name if name == "sqlc" else prefix + "/" + dest.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        archive = Path(temp) / "download"
        urlretrieve(src, archive)
        if (
            hashlib.sha256(archive.read_bytes()).hexdigest()
            != checksums[platform_id][name]
        ):
            raise RuntimeError("Tool checksum mismatch")
        if ext == "zip":
            with zipfile.ZipFile(archive) as z:
                dest.write_bytes(z.read(path))
        else:
            with tarfile.open(archive) as t:
                dest.write_bytes(t.extractfile(path).read())
        dest.chmod(0o755)
    return str(dest)
