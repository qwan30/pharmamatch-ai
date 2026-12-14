import argparse
import json
from pathlib import Path

from . import generate, verify


def main():
    parser = argparse.ArgumentParser(
        description="Build or verify synthetic WP11 development data."
    )
    parser.add_argument("--output", required=True, type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--small", action="store_true", help="Use the matching smoke profile"
    )
    action.add_argument(
        "--verify",
        action="store_true",
        help="Validate an existing profile without changing it",
    )
    args = parser.parse_args()
    try:
        manifest = (
            verify(args.output) if args.verify else generate(args.output, args.small)
        )
    except (OSError, ValueError) as err:
        parser.error(str(err))
    print(
        json.dumps(
            {k: v for k, v in manifest.items() if k != "files"},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
