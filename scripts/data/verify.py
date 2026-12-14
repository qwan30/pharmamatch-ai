"""Run a synthetic verification scope with the same contract as the CLI."""

import sys

from pharmamatch_data.cli import main

if __name__ == "__main__":
    sys.argv.insert(1, "verify")
    sys.exit(main())
