"""Manage only the isolated synthetic data stack."""

import argparse
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".local" / "dp.env"


def start():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("up", "down", "health"))
    cmd = p.parse_args().command
    if cmd == "up" and not ENV.exists():
        ENV.parent.mkdir(parents=True, exist_ok=True)
        with ENV.open("x", encoding="ascii") as f:
            for name in ("DP_ADMIN_PASSWORD", "DP_PASSWORD", "DP_OBJECT_PASSWORD"):
                print(f"{name}={secrets.token_hex(24)}", file=f)
    args = {
        "up": ["up", "-d", "--wait", "--wait-timeout", "120"],
        "down": ["down"],
        "health": ["ps"],
    }
    subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(ENV),
            "-p",
            "pmdata",
            "-f",
            "compose.data.yaml",
            *args[cmd],
        ],
        cwd=ROOT,
        check=True,
    )
    if cmd != "down":
        from pharmamatch_data.control import Control

        if cmd == "up":
            from iam import configure

            configure(ENV)
        Control("health").check()
        print("Verified control DB role and object buckets")


if __name__ == "__main__":
    start()
