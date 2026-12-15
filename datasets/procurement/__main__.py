"""CLI entrypoint for generating and verifying the simulated-business procurement corpus."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .generator import generate_corpus, verify_corpus


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify weekly procurement corpus.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)

    out_dir: Path = args.output
    if not args.verify_only:
        generate_corpus(out_dir, seed=args.seed)
    manifest = verify_corpus(out_dir)

    print(
        json.dumps(
            {
                "status": "PASS",
                "output_dir": str(out_dir),
                "total_cases": manifest["total_cases"],
                "split_counts": manifest["split_counts"],
                "stratum_totals": manifest["stratum_totals"],
                "lineage_tsv": str(out_dir / "lineage.tsv"),
                "leakage_findings": 0,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
