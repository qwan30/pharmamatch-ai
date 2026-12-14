"""Regenerate version-controlled JSON contracts from the runtime models."""

import json

from pharmamatch_data.acquisition import Receipt
from pharmamatch_data.sources import ROOT, Registry


def main() -> None:
    contracts = ROOT / "data/contracts"
    contracts.mkdir(parents=True, exist_ok=True)
    for filename, definition in (
        ("source.schema.json", Registry.json_schema()),
        ("acquisition-receipt.schema.json", Receipt.model_json_schema()),
    ):
        (contracts / filename).write_text(
            json.dumps(definition, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )


if __name__ == "__main__":
    main()
